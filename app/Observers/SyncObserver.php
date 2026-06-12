<?php

namespace App\Observers;

use App\Services\SyncService;
use Illuminate\Database\Eloquent\Model;

/**
 * Records create/update/delete of synced models into the change log so that
 * changes made anywhere (web UI, desktop CLI, mobile) propagate in real time.
 *
 * Skips events while SyncService is applying an inbound change to avoid
 * echoing a change straight back to the device that sent it.
 */
class SyncObserver
{
    public function __construct(private SyncService $sync) {}

    public function created(Model $model): void
    {
        $this->emit($model, 'create');
    }

    public function updated(Model $model): void
    {
        $this->emit($model, 'update');
    }

    public function deleted(Model $model): void
    {
        $this->emit($model, 'delete');
    }

    protected function emit(Model $model, string $action): void
    {
        if (SyncService::$applying || ! config('sync.enabled', true)) {
            return;
        }

        $entityType = array_search(get_class($model), config('sync.entities', []), true);
        if ($entityType === false) {
            return;
        }

        $userId = $this->sync->ownerOf($model);
        if ($userId === null) {
            return;
        }

        $this->sync->record(
            $userId,
            $entityType,
            $model->getKey(),
            $action,
            $action === 'delete' ? null : $model->getAttributes(),
            null // origin: web/server
        );
    }
}
