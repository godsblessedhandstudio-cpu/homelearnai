<?php

return [
    /*
    |--------------------------------------------------------------------------
    | Sync bridge toggle
    |--------------------------------------------------------------------------
    | Master switch. When false, model observers stop recording sync events
    | and the API still works but only reflects explicit pushes.
    */
    'enabled' => env('SYNC_ENABLED', true),

    /*
    |--------------------------------------------------------------------------
    | Pairing code lifetime (seconds)
    |--------------------------------------------------------------------------
    */
    'pairing_ttl' => env('SYNC_PAIRING_TTL', 600),

    /*
    |--------------------------------------------------------------------------
    | Real-time stream tuning
    |--------------------------------------------------------------------------
    | poll_interval: seconds between change-log checks for SSE / `sync:listen`.
    | stream_timeout: max lifetime (seconds) of a single SSE connection before
    |   the client is expected to reconnect (0 = no limit).
    */
    'poll_interval' => env('SYNC_POLL_INTERVAL', 1),
    'stream_timeout' => env('SYNC_STREAM_TIMEOUT', 300),

    /*
    |--------------------------------------------------------------------------
    | Synced entities
    |--------------------------------------------------------------------------
    | Maps the wire `entity_type` to its Eloquent model. Changing this list
    | changes what the mobile app and desktop CLI can manage and what gets
    | broadcast in real time.
    */
    'entities' => [
        'child' => \App\Models\Child::class,
        'subject' => \App\Models\Subject::class,
        'unit' => \App\Models\Unit::class,
        'topic' => \App\Models\Topic::class,
        'session' => \App\Models\Session::class,
        'flashcard' => \App\Models\Flashcard::class,
        'review' => \App\Models\Review::class,
    ],
];
