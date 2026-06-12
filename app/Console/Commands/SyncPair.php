<?php

namespace App\Console\Commands;

use App\Models\User;
use App\Services\SyncService;
use Illuminate\Console\Command;

/**
 * Pair a new client (mobile app or desktop CLI) with a user's homeschool data.
 *
 *   php artisan sync:pair you@example.com --name="iPhone" --type=mobile
 *   php artisan sync:pair you@example.com --type=desktop_cli --code-only
 *
 * Default prints a ready-to-use bearer token (server-trusted, for use on the
 * same machine). --code-only prints a short pairing code instead, to be
 * redeemed remotely via POST /api/sync/pair.
 */
class SyncPair extends Command
{
    protected $signature = 'sync:pair
        {email : Email of the user who owns the data}
        {--name= : Friendly device name}
        {--type=desktop_cli : mobile|desktop_cli|web}
        {--code-only : Issue a pairing code instead of a token}
        {--json : Machine-readable output}';

    protected $description = 'Pair a mobile/desktop client with a user for real-time sync';

    public function handle(SyncService $sync): int
    {
        $user = User::where('email', $this->argument('email'))->first();
        if (! $user) {
            $this->error("No user found with email {$this->argument('email')}");

            return self::FAILURE;
        }

        $type = $this->option('type') ?: 'desktop_cli';
        $name = $this->option('name') ?: ucfirst(str_replace('_', ' ', $type)).' device';

        if ($this->option('code-only')) {
            $device = $sync->createPairing((string) $user->id, $name, $type);
            $payload = [
                'device_id' => $device->id,
                'pairing_code' => $device->pairing_code,
                'expires_at' => $device->pairing_expires_at->toIso8601String(),
            ];
            if ($this->option('json')) {
                $this->line(json_encode($payload));
            } else {
                $this->info("Pairing code for {$name}: {$device->pairing_code}");
                $this->line('Redeem within '.config('sync.pairing_ttl').'s via POST /api/sync/pair {"code":"..."}');
            }

            return self::SUCCESS;
        }

        $device = $sync->provisionDevice((string) $user->id, $name, $type);
        $payload = [
            'device_id' => $device->id,
            'name' => $device->name,
            'type' => $device->type,
            'token' => $device->plain_token,
            'cursor' => $sync->latestCursor((string) $user->id),
        ];

        if ($this->option('json')) {
            $this->line(json_encode($payload));
        } else {
            $this->info("Paired '{$device->name}' ({$device->type}) for {$user->email}");
            $this->newLine();
            $this->line('  Bearer token (store securely, shown once):');
            $this->line('  '.$device->plain_token);
            $this->newLine();
            $this->line('  Use it as:  Authorization: Bearer <token>');
        }

        return self::SUCCESS;
    }
}
