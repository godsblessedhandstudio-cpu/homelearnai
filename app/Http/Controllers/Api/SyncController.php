<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\SyncDevice;
use App\Services\SyncService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\StreamedResponse;

/**
 * REST + SSE surface that the mobile app (and any other client, including the
 * desktop CLI) uses to pair, exchange full state, push changes, and receive
 * real-time updates.
 *
 * Wire protocol is documented in docs/MOBILE_SYNC_CLI.md.
 */
class SyncController extends Controller
{
    public function __construct(private SyncService $sync) {}

    /**
     * POST /api/sync/pair  { code, name?, type? }   (public)
     * Exchange a pairing code (from `php artisan sync:pair`) for a token.
     */
    public function pair(Request $request): JsonResponse
    {
        $validated = $request->validate([
            'code' => ['required', 'string'],
            'name' => ['nullable', 'string', 'max:120'],
            'type' => ['nullable', 'in:mobile,desktop_cli,web'],
        ]);

        $device = $this->sync->redeemPairingCode($validated['code']);
        if (! $device) {
            return response()->json([
                'error' => 'invalid_code',
                'message' => 'Pairing code is invalid or expired.',
            ], 422);
        }

        // Let the redeeming client override the placeholder name/type.
        $device->forceFill(array_filter([
            'name' => $validated['name'] ?? null,
            'type' => $validated['type'] ?? null,
        ]))->save();

        return response()->json([
            'token' => $device->plain_token,
            'device' => [
                'id' => $device->id,
                'name' => $device->name,
                'type' => $device->type,
            ],
            'cursor' => $this->sync->latestCursor($device->user_id),
        ]);
    }

    /**
     * GET /api/sync/snapshot  -> full current state + resume cursor.
     */
    public function snapshot(Request $request): JsonResponse
    {
        $device = $this->device($request);

        return response()->json($this->sync->snapshot($device->user_id));
    }

    /**
     * GET /api/sync/pull?since=<cursor>  -> incremental changes.
     */
    public function pull(Request $request): JsonResponse
    {
        $device = $this->device($request);
        $since = (int) $request->query('since', 0);
        $events = $this->sync->eventsSince($device->user_id, $since);
        $cursor = $events->isNotEmpty() ? $events->last()['cursor'] : $since;

        return response()->json([
            'events' => $events->values(),
            'cursor' => $cursor,
            'head' => $this->sync->latestCursor($device->user_id),
        ]);
    }

    /**
     * POST /api/sync/push  { changes: [ {entity, action, id?, payload?}, ... ] }
     * Full management: create/update/delete across the homeschool graph.
     */
    public function push(Request $request): JsonResponse
    {
        $device = $this->device($request);
        $validated = $request->validate([
            'changes' => ['required', 'array', 'min:1'],
            'changes.*.entity' => ['required', 'string'],
            'changes.*.action' => ['required', 'in:create,update,delete'],
        ]);

        $results = $this->sync->applyBatch($device, $validated['changes']);

        return response()->json([
            'results' => $results,
            'cursor' => $this->sync->latestCursor($device->user_id),
        ]);
    }

    /**
     * GET /api/sync/stream?since=<cursor>  -> Server-Sent Events real-time feed.
     * Keeps the connection open and emits each new change as it lands.
     */
    public function stream(Request $request): StreamedResponse
    {
        $device = $this->device($request);
        $userId = $device->user_id;
        $cursor = (int) $request->query('since', $this->sync->latestCursor($userId));
        $sync = $this->sync;

        $interval = (int) config('sync.poll_interval', 1);
        $timeout = (int) config('sync.stream_timeout', 300);
        $start = time();

        $response = new StreamedResponse(function () use ($sync, $userId, $cursor, $interval, $timeout, $start, $device) {
            @set_time_limit(0);
            echo "event: ready\ndata: {\"cursor\":{$cursor}}\n\n";
            $this->flush();

            while (true) {
                if ($timeout > 0 && (time() - $start) >= $timeout) {
                    echo "event: timeout\ndata: {\"cursor\":{$cursor}}\n\n";
                    $this->flush();
                    break;
                }
                if (connection_aborted()) {
                    break;
                }

                $events = $sync->eventsSince($userId, $cursor);
                foreach ($events as $event) {
                    $cursor = $event['cursor'];
                    echo 'data: '.json_encode($event)."\n\n";
                }
                if ($events->isNotEmpty()) {
                    $device->touchSeen();
                    $this->flush();
                } else {
                    echo ": keep-alive\n\n"; // comment frame keeps proxies happy
                    $this->flush();
                }

                sleep(max(1, $interval));
            }
        });

        $response->headers->set('Content-Type', 'text/event-stream');
        $response->headers->set('Cache-Control', 'no-cache');
        $response->headers->set('X-Accel-Buffering', 'no');
        $response->headers->set('Connection', 'keep-alive');

        return $response;
    }

    private function flush(): void
    {
        if (function_exists('ob_get_level')) {
            while (ob_get_level() > 0) {
                @ob_end_flush();
            }
        }
        @flush();
    }

    private function device(Request $request): SyncDevice
    {
        return $request->attributes->get('sync_device');
    }
}
