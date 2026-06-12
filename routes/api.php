<?php

use App\Http\Controllers\Api\SyncController;
use Illuminate\Support\Facades\Route;

/*
|--------------------------------------------------------------------------
| Sync API
|--------------------------------------------------------------------------
| Token-authenticated JSON + SSE surface used by the mobile app and the
| desktop CLI to keep homeschool data in real-time sync. Protocol details
| live in docs/MOBILE_SYNC_CLI.md.
*/

Route::prefix('sync')->group(function () {
    // Public: exchange a pairing code for a device token.
    Route::post('pair', [SyncController::class, 'pair']);

    // Authenticated with: Authorization: Bearer <device-token>
    Route::middleware('sync.auth')->group(function () {
        Route::get('snapshot', [SyncController::class, 'snapshot']);
        Route::get('pull', [SyncController::class, 'pull']);
        Route::post('push', [SyncController::class, 'push']);
        Route::get('stream', [SyncController::class, 'stream']);
    });
});
