<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * One row in the append-only change log. The auto-increment `id` is the global
 * sync cursor clients use to pull incremental changes.
 *
 * @property int $id
 * @property string $user_id
 * @property int|null $device_id
 * @property string $entity_type
 * @property string|null $entity_id
 * @property string $action
 * @property array|null $payload
 */
class SyncEvent extends Model
{
    public const UPDATED_AT = null; // change log is append-only

    protected $fillable = [
        'user_id',
        'device_id',
        'entity_type',
        'entity_id',
        'action',
        'payload',
    ];

    protected $casts = [
        'payload' => 'array',
        'device_id' => 'integer',
    ];

    public function toEnvelope(): array
    {
        return [
            'cursor' => (int) $this->id,
            'entity' => $this->entity_type,
            'id' => $this->entity_id,
            'action' => $this->action,
            'origin_device_id' => $this->device_id,
            'payload' => $this->payload,
            'at' => optional($this->created_at)->toIso8601String(),
        ];
    }
}
