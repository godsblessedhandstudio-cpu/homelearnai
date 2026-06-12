<?php

namespace App\Console\Commands;

use App\Models\SyncDevice;
use App\Services\SyncService;
use Illuminate\Console\Command;

/**
 * Apply changes from a desktop CLI into the shared data + change log.
 *
 *   echo '{"entity":"subject","action":"create","payload":{"name":"Math","child_id":1}}' \
 *     | php artisan sync:push --device=12
 *
 * Accepts a single JSON change object or a JSON array of them on stdin (or via
 * --change). Goes through the same SyncService path as the mobile API, so the
 * write is owned, validated, and broadcast to every other paired client.
 */
class SyncPush extends Command
{
    protected $signature = 'sync:push
        {--device= : Acting device id (its user owns the write)}
        {--change= : Inline JSON change instead of stdin}
        {--json : Machine-readable result output}';

    protected $description = 'Apply a change from the desktop CLI into the sync bridge';

    public function handle(SyncService $sync): int
    {
        $device = SyncDevice::find($this->option('device'));
        if (! $device || ! $device->isPaired()) {
            $this->error('Provide a valid --device id of a paired device (see: sync:devices).');

            return self::FAILURE;
        }

        $raw = $this->option('change') ?: stream_get_contents(STDIN);
        $raw = trim((string) $raw);
        if ($raw === '') {
            $this->error('No change provided on stdin or via --change.');

            return self::FAILURE;
        }

        $decoded = json_decode($raw, true);
        if (! is_array($decoded)) {
            $this->error('Input is not valid JSON.');

            return self::FAILURE;
        }

        // Allow either a single change object or a list of them.
        $changes = array_is_list($decoded) ? $decoded : [$decoded];
        $results = $sync->applyBatch($device, $changes);

        if ($this->option('json')) {
            $this->line(json_encode([
                'results' => $results,
                'cursor' => $sync->latestCursor($device->user_id),
            ]));

            return self::SUCCESS;
        }

        foreach ($results as $r) {
            if ($r['ok'] ?? false) {
                $this->info(sprintf('OK  %s %s #%s (cursor %d)', $r['action'], $r['entity'], $r['id'] ?? '?', $r['cursor']));
            } else {
                $this->error(sprintf('ERR %s %s: %s', $r['action'] ?? '?', $r['entity'] ?? '?', $r['error'] ?? 'failed'));
            }
        }

        return self::SUCCESS;
    }
}
