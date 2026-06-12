<?php

namespace App\Http\Middleware;

use App\Models\SyncDevice;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Authenticates sync API requests via `Authorization: Bearer <device-token>`.
 * On success the resolved SyncDevice is available as $request->attributes->get('sync_device').
 */
class SyncTokenAuth
{
    public function handle(Request $request, Closure $next): Response
    {
        $token = $request->bearerToken() ?: $request->query('token');
        $device = SyncDevice::findByToken($token);

        if (! $device) {
            return response()->json([
                'error' => 'unauthorized',
                'message' => 'Missing or invalid sync device token.',
            ], 401);
        }

        $device->touchSeen();
        $request->attributes->set('sync_device', $device);

        return $next($request);
    }
}
