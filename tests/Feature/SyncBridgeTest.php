<?php

namespace Tests\Feature;

use App\Models\Child;
use App\Models\Subject;
use App\Models\SyncDevice;
use App\Models\SyncEvent;
use App\Models\User;
use App\Services\SyncService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Covers the mobile <-> desktop-CLI sync bridge: pairing, snapshot, push
 * (full management), incremental pull, and real-time change recording.
 */
class SyncBridgeTest extends TestCase
{
    use RefreshDatabase;

    private User $user;

    private SyncService $sync;

    protected function setUp(): void
    {
        parent::setUp();
        $this->user = User::factory()->create();
        $this->sync = app(SyncService::class);
    }

    private function token(string $type = 'mobile'): array
    {
        $device = $this->sync->provisionDevice((string) $this->user->id, 'Test '.$type, $type);

        return [$device, ['Authorization' => 'Bearer '.$device->plain_token]];
    }

    public function test_pairing_code_can_be_redeemed_for_a_token(): void
    {
        $device = $this->sync->createPairing((string) $this->user->id, 'iPhone', 'mobile');

        $response = $this->postJson('/api/sync/pair', [
            'code' => $device->pairing_code,
            'name' => 'My iPhone',
            'type' => 'mobile',
        ]);

        $response->assertOk()
            ->assertJsonStructure(['token', 'device' => ['id', 'name', 'type'], 'cursor']);

        $this->assertNotNull(SyncDevice::find($device->id)->token_hash);
    }

    public function test_invalid_pairing_code_is_rejected(): void
    {
        $this->postJson('/api/sync/pair', ['code' => 'NOPE-NOPE'])
            ->assertStatus(422)
            ->assertJson(['error' => 'invalid_code']);
    }

    public function test_requests_without_a_token_are_unauthorized(): void
    {
        $this->getJson('/api/sync/snapshot')->assertStatus(401);
    }

    public function test_push_creates_entities_and_records_events(): void
    {
        [$device, $headers] = $this->token();

        $child = Child::factory()->create(['user_id' => $this->user->id]);

        $response = $this->withHeaders($headers)->postJson('/api/sync/push', [
            'changes' => [
                ['entity' => 'subject', 'action' => 'create', 'payload' => [
                    'name' => 'Mathematics', 'color' => '#FF6B6B', 'child_id' => $child->id,
                ]],
            ],
        ]);

        $response->assertOk();
        $result = $response->json('results.0');
        $this->assertTrue($result['ok']);
        $this->assertSame('create', $result['action']);

        // Subject was created, owned by this device's user.
        $this->assertDatabaseHas('subjects', [
            'id' => $result['id'],
            'name' => 'Mathematics',
            'user_id' => $this->user->id,
        ]);

        // A sync event was logged with the originating device.
        $this->assertDatabaseHas('sync_events', [
            'entity_type' => 'subject',
            'entity_id' => (string) $result['id'],
            'action' => 'create',
            'device_id' => $device->id,
        ]);
    }

    public function test_push_can_update_and_delete(): void
    {
        [, $headers] = $this->token();
        $child = Child::factory()->create(['user_id' => $this->user->id]);
        $subject = Subject::factory()->create(['user_id' => $this->user->id, 'child_id' => $child->id]);

        $this->withHeaders($headers)->postJson('/api/sync/push', [
            'changes' => [['entity' => 'subject', 'action' => 'update', 'id' => $subject->id, 'payload' => ['name' => 'Algebra']]],
        ])->assertOk();
        $this->assertDatabaseHas('subjects', ['id' => $subject->id, 'name' => 'Algebra']);

        $this->withHeaders($headers)->postJson('/api/sync/push', [
            'changes' => [['entity' => 'subject', 'action' => 'delete', 'id' => $subject->id]],
        ])->assertOk();
        $this->assertDatabaseMissing('subjects', ['id' => $subject->id]);
    }

    public function test_a_device_cannot_modify_another_users_data(): void
    {
        [, $headers] = $this->token();
        $other = User::factory()->create();
        $otherChild = Child::factory()->create(['user_id' => $other->id]);
        $otherSubject = Subject::factory()->create(['user_id' => $other->id, 'child_id' => $otherChild->id]);

        // Update attempt on a foreign subject: resolveOwned returns null, so this
        // creates a NEW subject owned by the acting user instead of touching theirs.
        $this->withHeaders($headers)->postJson('/api/sync/push', [
            'changes' => [['entity' => 'subject', 'action' => 'update', 'id' => $otherSubject->id, 'payload' => ['name' => 'Hijacked', 'child_id' => $otherChild->id]]],
        ])->assertOk();

        $this->assertDatabaseHas('subjects', ['id' => $otherSubject->id, 'name' => $otherSubject->name]);
    }

    public function test_pull_returns_changes_after_cursor(): void
    {
        [, $headers] = $this->token();
        $child = Child::factory()->create(['user_id' => $this->user->id]);

        $start = $this->sync->latestCursor((string) $this->user->id);

        // A change made through normal Eloquent (e.g. the web UI) must be picked up.
        Subject::factory()->create(['user_id' => $this->user->id, 'child_id' => $child->id]);

        $response = $this->withHeaders($headers)->getJson('/api/sync/pull?since='.$start);
        $response->assertOk();

        $events = collect($response->json('events'));
        $this->assertTrue($events->contains(fn ($e) => $e['entity'] === 'subject' && $e['action'] === 'create'));
        $this->assertGreaterThan($start, $response->json('cursor'));
    }

    public function test_snapshot_returns_owned_state_only(): void
    {
        [, $headers] = $this->token();
        $child = Child::factory()->create(['user_id' => $this->user->id]);
        Subject::factory()->create(['user_id' => $this->user->id, 'child_id' => $child->id]);

        $other = User::factory()->create();
        Child::factory()->create(['user_id' => $other->id]);

        $response = $this->withHeaders($headers)->getJson('/api/sync/snapshot');
        $response->assertOk()->assertJsonStructure(['cursor', 'generated_at', 'data' => ['child', 'subject']]);

        $this->assertCount(1, $response->json('data.child'));
        $this->assertCount(1, $response->json('data.subject'));
    }

    public function test_applying_a_change_does_not_echo_an_extra_event(): void
    {
        [$device, $headers] = $this->token();
        $child = Child::factory()->create(['user_id' => $this->user->id]);

        $before = SyncEvent::count();
        $this->withHeaders($headers)->postJson('/api/sync/push', [
            'changes' => [['entity' => 'subject', 'action' => 'create', 'payload' => ['name' => 'Science', 'child_id' => $child->id]]],
        ])->assertOk();

        // Exactly one event for the push (observer suppressed while applying).
        $this->assertSame($before + 1, SyncEvent::count());
    }
}
