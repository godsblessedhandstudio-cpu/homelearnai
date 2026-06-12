<?php

namespace App\Console\Commands;

use App\Models\SyncDevice;
use App\Models\User;
use Illuminate\Console\Command;

/**
 * List paired devices (optionally for one user) and revoke them.
 *
 *   php artisan sync:devices
 *   php artisan sync:devices you@example.com
 *   php artisan sync:devices --revoke=12
 */
class SyncDevices extends Command
{
    protected $signature = 'sync:devices
        {email? : Filter to one user}
        {--revoke= : Revoke (delete) a device by id}';

    protected $description = 'List or revoke paired sync devices';

    public function handle(): int
    {
        if ($id = $this->option('revoke')) {
            $device = SyncDevice::find($id);
            if (! $device) {
                $this->error("No device with id {$id}");

                return self::FAILURE;
            }
            $device->delete();
            $this->info("Revoked device #{$id} ({$device->name}).");

            return self::SUCCESS;
        }

        $query = SyncDevice::query()->orderByDesc('last_seen_at');
        if ($email = $this->argument('email')) {
            $user = User::where('email', $email)->first();
            if (! $user) {
                $this->error("No user found with email {$email}");

                return self::FAILURE;
            }
            $query->where('user_id', (string) $user->id);
        }

        $devices = $query->get();
        if ($devices->isEmpty()) {
            $this->line('No paired devices.');

            return self::SUCCESS;
        }

        $this->table(
            ['ID', 'User', 'Name', 'Type', 'Paired', 'Last seen', 'Status'],
            $devices->map(fn (SyncDevice $d) => [
                $d->id,
                $d->user_id,
                $d->name,
                $d->type,
                optional($d->paired_at)->toDateTimeString() ?? '—',
                optional($d->last_seen_at)->diffForHumans() ?? 'never',
                $d->isPaired() ? 'active' : 'pending',
            ])->all()
        );

        return self::SUCCESS;
    }
}
