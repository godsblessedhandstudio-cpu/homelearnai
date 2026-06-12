<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Mobile <-> Desktop CLI sync bridge.
 *
 * - sync_devices: every paired client (mobile app, desktop CLI, web) that may
 *   read/write the homeschool data over the sync API.
 * - sync_events: an append-only change log. The auto-incrementing `id` doubles
 *   as the global sync cursor that clients use to pull "everything since X".
 *
 * user_id is stored as a string because ownership keys are mixed across the
 * existing schema (children.user_id is bigint, subjects.user_id is a uuid
 * string). Storing it as a string lets the bridge work with both.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('sync_devices', function (Blueprint $table) {
            $table->id();
            $table->string('user_id')->index();
            $table->string('name');
            $table->string('type')->default('mobile'); // mobile | desktop_cli | web
            $table->string('token_hash')->nullable()->unique();
            $table->string('pairing_code', 12)->nullable()->index();
            $table->timestamp('pairing_expires_at')->nullable();
            $table->timestamp('paired_at')->nullable();
            $table->timestamp('last_seen_at')->nullable();
            $table->unsignedBigInteger('last_cursor')->default(0);
            $table->timestamps();
        });

        Schema::create('sync_events', function (Blueprint $table) {
            $table->bigIncrements('id'); // global sync cursor
            $table->string('user_id')->index();
            $table->unsignedBigInteger('device_id')->nullable(); // origin device, null = web/server
            $table->string('entity_type');                       // child, subject, unit, ...
            $table->string('entity_id')->nullable();             // id of the affected row
            $table->string('action');                            // create | update | delete
            $table->json('payload')->nullable();
            $table->timestamp('created_at')->nullable();

            $table->index(['user_id', 'id']);
            $table->index(['entity_type', 'entity_id']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('sync_events');
        Schema::dropIfExists('sync_devices');
    }
};
