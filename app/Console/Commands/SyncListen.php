<?php

namespace App\Console\Commands;

use App\Models\User;
use App\Services\SyncService;
use Illuminate\Console\Command;

/**
 * Real-time change feed on stdout — the bridge a desktop CLI pipes into.
 *
 *   php artisan sync:listen you@example.com --json | my-desktop-cli ingest
 *
 * Emits one NDJSON change envelope per line as edits land (from the mobile
 * app, the web UI, or anywhere). Resumes from --since cursor if given.
 */
class SyncListen extends Command
{
    protected $signature = 'sync:listen
        {email : Email of the user whose changes to follow}
        {--since= : Resume after this cursor (default: now)}
        {--json : Emit raw NDJSON envelopes (best for piping)}
        {--once : Print pending changes and exit (no live tail)}';

    protected $description = 'Stream real-time sync changes for a user to stdout';

    public function handle(SyncService $sync): int
    {
        $user = User::where('email', $this->argument('email'))->first();
        if (! $user) {
            $this->error("No user found with email {$this->argument('email')}");

            return self::FAILURE;
        }

        $userId = (string) $user->id;
        $cursor = $this->option('since') !== null
            ? (int) $this->option('since')
            : $sync->latestCursor($userId);

        if (! $this->option('json')) {
            $this->info("Listening for changes for {$user->email} (cursor > {$cursor}). Ctrl+C to stop.");
        }

        $interval = max(1, (int) config('sync.poll_interval', 1));

        do {
            $events = $sync->eventsSince($userId, $cursor);
            foreach ($events as $event) {
                $cursor = $event['cursor'];
                if ($this->option('json')) {
                    $this->output->writeln(json_encode($event));
                } else {
                    $this->line(sprintf(
                        '[#%d] %s %s %s',
                        $event['cursor'],
                        strtoupper($event['action']),
                        $event['entity'],
                        $event['id'] ?? ''
                    ));
                }
            }

            if ($this->option('once')) {
                break;
            }

            if ($events->isEmpty()) {
                sleep($interval);
            }
        } while (true);

        return self::SUCCESS;
    }
}
