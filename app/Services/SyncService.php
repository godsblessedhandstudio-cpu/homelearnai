<?php

namespace App\Services;

use App\Models\SyncDevice;
use App\Models\SyncEvent;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\DB;

/**
 * Heart of the mobile <-> desktop-CLI sync bridge.
 *
 * Responsibilities:
 *  - pairing devices and minting tokens
 *  - recording changes into the append-only sync_events log
 *  - applying inbound changes from a client (full management)
 *  - producing snapshots and incremental pulls
 *
 * Both the REST API (mobile app) and the Artisan commands (desktop CLI bridge)
 * go through this single service, so the two stay byte-for-byte consistent.
 */
class SyncService
{
    /**
     * While true, model observers must NOT record sync events. Prevents an
     * inbound change from echoing straight back out to the originating client.
     */
    public static bool $applying = false;

    /**
     * Create an unpaired device row and a one-time pairing code. The code is
     * exchanged for a bearer token via SyncService::redeemPairingCode().
     */
    public function createPairing(string $userId, string $name, string $type): SyncDevice
    {
        $type = in_array($type, SyncDevice::TYPES, true) ? $type : 'mobile';

        return SyncDevice::create([
            'user_id' => $userId,
            'name' => $name,
            'type' => $type,
            'pairing_code' => $this->generatePairingCode(),
            'pairing_expires_at' => Carbon::now()->addSeconds((int) config('sync.pairing_ttl', 600)),
        ]);
    }

    /**
     * Exchange a still-valid pairing code for a bearer token. Returns the
     * device with its plaintext token attached as ->plain_token, or null.
     */
    public function redeemPairingCode(string $code): ?SyncDevice
    {
        $device = SyncDevice::query()
            ->whereNull('token_hash')
            ->where('pairing_code', strtoupper(trim($code)))
            ->where('pairing_expires_at', '>', Carbon::now())
            ->first();

        if (! $device) {
            return null;
        }

        $device->plain_token = $device->issueToken();

        return $device;
    }

    /**
     * Create a device and immediately mint a token (server-trusted path, used
     * by the `sync:pair` Artisan command running on the same machine).
     */
    public function provisionDevice(string $userId, string $name, string $type): SyncDevice
    {
        $device = $this->createPairing($userId, $name, $type);
        $device->plain_token = $device->issueToken();

        return $device;
    }

    // ---------------------------------------------------------------------
    // Change log
    // ---------------------------------------------------------------------

    /**
     * Append a change to the log so every other paired device can see it.
     */
    public function record(
        string $userId,
        string $entityType,
        string|int|null $entityId,
        string $action,
        ?array $payload = null,
        ?int $originDeviceId = null
    ): SyncEvent {
        return SyncEvent::create([
            'user_id' => (string) $userId,
            'device_id' => $originDeviceId,
            'entity_type' => $entityType,
            'entity_id' => $entityId === null ? null : (string) $entityId,
            'action' => $action,
            'payload' => $payload,
            'created_at' => Carbon::now(),
        ]);
    }

    /**
     * Events for a user after the given cursor, oldest first.
     *
     * @return \Illuminate\Support\Collection<int, array>
     */
    public function eventsSince(string $userId, int $cursor, int $limit = 500)
    {
        return SyncEvent::query()
            ->where('user_id', (string) $userId)
            ->where('id', '>', $cursor)
            ->orderBy('id')
            ->limit($limit)
            ->get()
            ->map->toEnvelope();
    }

    public function latestCursor(string $userId): int
    {
        return (int) SyncEvent::query()
            ->where('user_id', (string) $userId)
            ->max('id');
    }

    // ---------------------------------------------------------------------
    // Applying inbound changes (full management)
    // ---------------------------------------------------------------------

    /**
     * Apply a batch of changes coming from a client. Each change is:
     *   ['entity' => 'subject', 'action' => 'create|update|delete',
     *    'id' => <optional>, 'payload' => [...]]
     *
     * Returns a result list aligned with the input, including server ids and
     * the cursor produced for each accepted change.
     */
    public function applyBatch(SyncDevice $device, array $changes): array
    {
        $results = [];

        foreach ($changes as $change) {
            try {
                $results[] = $this->applyOne($device, $change);
            } catch (\Throwable $e) {
                $results[] = [
                    'ok' => false,
                    'entity' => $change['entity'] ?? null,
                    'action' => $change['action'] ?? null,
                    'error' => $e->getMessage(),
                ];
            }
        }

        return $results;
    }

    protected function applyOne(SyncDevice $device, array $change): array
    {
        $entityType = $change['entity'] ?? null;
        $action = $change['action'] ?? null;
        $payload = $change['payload'] ?? [];
        $modelClass = $this->modelFor($entityType);

        if (! $modelClass) {
            throw new \InvalidArgumentException("Unknown entity type: {$entityType}");
        }

        return DB::transaction(function () use ($device, $entityType, $action, $payload, $change, $modelClass) {
            self::$applying = true;
            try {
                if ($action === 'delete') {
                    $model = $this->resolveOwned($modelClass, $change['id'] ?? null, $device->user_id);
                    if ($model) {
                        $model->delete();
                    }
                    $event = $this->record($device->user_id, $entityType, $change['id'] ?? null, 'delete', null, $device->id);

                    return $this->result(true, $entityType, 'delete', $change['id'] ?? null, $event);
                }

                /** @var Model $model */
                $model = $this->resolveOwned($modelClass, $change['id'] ?? null, $device->user_id)
                    ?? new $modelClass;

                $attributes = $this->sanitizeOwnership($entityType, $payload, $device->user_id);
                $model->fill($attributes);
                $this->enforceOwnership($entityType, $model, $device->user_id);

                // Refuse writes whose (possibly client-supplied) parent FK points
                // into another user's tree.
                $owner = $this->ownerOf($model);
                if ($owner !== null && $owner !== (string) $device->user_id) {
                    throw new \RuntimeException("Refusing to write {$entityType} owned by another user.");
                }

                $model->save();

                $resolvedAction = $model->wasRecentlyCreated ? 'create' : 'update';
                $event = $this->record(
                    $device->user_id,
                    $entityType,
                    $model->getKey(),
                    $resolvedAction,
                    $this->serialize($model),
                    $device->id
                );

                return $this->result(true, $entityType, $resolvedAction, $model->getKey(), $event);
            } finally {
                self::$applying = false;
            }
        });
    }

    // ---------------------------------------------------------------------
    // Snapshot
    // ---------------------------------------------------------------------

    /**
     * Full current state for a user across every synced entity, plus the
     * cursor the client should resume incremental pulls from.
     */
    public function snapshot(string $userId): array
    {
        $data = [];
        foreach (config('sync.entities', []) as $type => $modelClass) {
            $data[$type] = $this->ownedQuery($modelClass, $userId)
                ->get()
                ->map(fn (Model $m) => $this->serialize($m))
                ->values()
                ->all();
        }

        return [
            'cursor' => $this->latestCursor($userId),
            'generated_at' => Carbon::now()->toIso8601String(),
            'data' => $data,
        ];
    }

    // ---------------------------------------------------------------------
    // Ownership helpers
    // ---------------------------------------------------------------------

    public function modelFor(?string $entityType): ?string
    {
        return config("sync.entities.{$entityType}");
    }

    /**
     * Resolve the owning user id for any synced model by walking relations.
     */
    public function ownerOf(Model $model): ?string
    {
        return match (true) {
            isset($model->user_id) => (string) $model->user_id,
            isset($model->child_id) && method_exists($model, 'child') => optional($model->child)->user_id,
            isset($model->subject_id) && method_exists($model, 'subject') => optional($model->subject)->user_id,
            isset($model->unit_id) && method_exists($model, 'unit') => optional(optional($model->unit)->subject)->user_id,
            isset($model->topic_id) && method_exists($model, 'topic') => optional(optional(optional($model->topic)->unit)->subject)->user_id,
            default => null,
        };
    }

    /**
     * Scope a query to rows owned by the user (handles the relation walk for
     * entities that don't carry user_id directly).
     */
    protected function ownedQuery(string $modelClass, string $userId)
    {
        $query = $modelClass::query();
        $instance = new $modelClass;
        $columns = $instance->getFillable();

        if (in_array('user_id', $columns, true)) {
            return $query->where('user_id', $userId);
        }
        if (in_array('child_id', $columns, true)) {
            return $query->whereHas('child', fn ($q) => $q->where('user_id', $userId));
        }
        if (in_array('subject_id', $columns, true)) {
            return $query->whereHas('subject', fn ($q) => $q->where('user_id', $userId));
        }

        // Flashcards may be attached to a unit OR a topic (topic-only cards
        // carry a null unit_id), so ownership can flow through either path.
        $hasUnit = in_array('unit_id', $columns, true);
        $hasTopic = in_array('topic_id', $columns, true);
        if ($hasUnit || $hasTopic) {
            return $query->where(function ($q) use ($userId, $hasUnit, $hasTopic) {
                if ($hasUnit) {
                    $q->whereHas('unit.subject', fn ($s) => $s->where('user_id', $userId));
                }
                if ($hasTopic) {
                    $q->orWhereHas('topic.unit.subject', fn ($s) => $s->where('user_id', $userId));
                }
            });
        }

        return $query->whereRaw('1 = 0'); // unknown ownership -> deny
    }

    protected function resolveOwned(string $modelClass, $id, string $userId): ?Model
    {
        if (! $id) {
            return null;
        }
        $model = $modelClass::find($id);
        if (! $model) {
            return null;
        }

        return $this->ownerOf($model) === (string) $userId ? $model : null;
    }

    /**
     * Strip client-supplied owner keys that don't match this device's user so
     * a device can never write into another user's tree.
     */
    protected function sanitizeOwnership(string $entityType, array $payload, string $userId): array
    {
        unset($payload['id'], $payload['created_at'], $payload['updated_at']);

        if ($entityType === 'child' || $entityType === 'subject') {
            $payload['user_id'] = $userId;
        }

        return $payload;
    }

    protected function enforceOwnership(string $entityType, Model $model, string $userId): void
    {
        if (in_array($entityType, ['child', 'subject'], true)) {
            $model->user_id = $userId;
        }
    }

    protected function serialize(Model $model): array
    {
        return $model->fresh() ? $model->fresh()->getAttributes() : $model->getAttributes();
    }

    protected function result(bool $ok, ?string $entity, ?string $action, $id, SyncEvent $event): array
    {
        return [
            'ok' => $ok,
            'entity' => $entity,
            'action' => $action,
            'id' => $id === null ? null : (string) $id,
            'cursor' => (int) $event->id,
        ];
    }

    protected function generatePairingCode(): string
    {
        // Unambiguous alphabet (no 0/O/1/I), grouped XXXX-XXXX for typing.
        $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
        $code = '';
        for ($i = 0; $i < 8; $i++) {
            $code .= $alphabet[random_int(0, strlen($alphabet) - 1)];
        }

        return substr($code, 0, 4).'-'.substr($code, 4);
    }
}
