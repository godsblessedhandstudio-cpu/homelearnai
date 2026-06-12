<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Support\Carbon;
use Illuminate\Support\Str;

/**
 * A paired client allowed to read/write homeschool data through the sync API.
 *
 * @property string $user_id
 * @property string $name
 * @property string $type
 * @property int $last_cursor
 */
class SyncDevice extends Model
{
    protected $fillable = [
        'user_id',
        'name',
        'type',
        'token_hash',
        'pairing_code',
        'pairing_expires_at',
        'paired_at',
        'last_seen_at',
        'last_cursor',
    ];

    protected $casts = [
        'pairing_expires_at' => 'datetime',
        'paired_at' => 'datetime',
        'last_seen_at' => 'datetime',
        'last_cursor' => 'integer',
    ];

    protected $hidden = [
        'token_hash',
    ];

    public const TYPES = ['mobile', 'desktop_cli', 'web'];

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class, 'user_id');
    }

    /**
     * Issue a fresh API token for this device and persist its hash.
     * Returns the plaintext token (shown to the operator exactly once).
     */
    public function issueToken(): string
    {
        $plain = Str::random(48);
        $this->forceFill([
            'token_hash' => hash('sha256', $plain),
            'pairing_code' => null,
            'pairing_expires_at' => null,
            'paired_at' => $this->paired_at ?? Carbon::now(),
        ])->save();

        return $plain;
    }

    public function isPaired(): bool
    {
        return ! empty($this->token_hash);
    }

    /**
     * Locate a device by its plaintext bearer token.
     */
    public static function findByToken(?string $plain): ?self
    {
        if (empty($plain)) {
            return null;
        }

        return static::query()
            ->whereNotNull('token_hash')
            ->where('token_hash', hash('sha256', $plain))
            ->first();
    }

    public function touchSeen(): void
    {
        $this->forceFill(['last_seen_at' => Carbon::now()])->saveQuietly();
    }
}
