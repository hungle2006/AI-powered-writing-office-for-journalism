// Staged bridge only; not imported by the serving Worker. The caller loads
// operator-pinned provider observations and the exact owner-approved route.
import {plan, MAX_HEALTH_AGE_MS} from '../../services/cloud_resource_core/core.mjs';
import {authorizeBoundCloudDispatch} from './cloud-resource-budget.mjs';
import {sha256} from './workflow-background-model.mjs';

export async function authorizePlannedAppwrite(db, request, {
    enabled = false, planning, approved, clock = () => Math.floor(Date.now() / 1000),
} = {}) {
    if (enabled !== true || !approved || approved.nodeId !== 'appwrite-01'
        || approved.poolId !== request?.poolId || approved.nodeId !== request?.nodeId
        || typeof request?.bindingSha256 !== 'string' || !/^[a-f0-9]{64}$/.test(request.bindingSha256)
        || typeof clock !== 'function') return 'held';
    let routeBinding, deadlineS;
    try {
        const time = clock();
        const wanted = {capability:'statistics',unit:request.unit,units:request.units,approved};
        const decision = plan(wanted,{...planning,now:time * 1000});
        if (decision.candidates[0] !== approved.nodeId || !Number.isSafeInteger(request.deadlineS)) return 'held';
        // Keep the atomic grant inside both observations' validity windows,
        // even when a D1 reply or a local computation arrives late.
        const health = planning.states[approved.nodeId];
        const quota = planning.quotas[approved.poolId];
        deadlineS = Math.min(request.deadlineS, Math.floor(health.validUntil / 1000),
            Math.floor(health.observedAt / 1000) + MAX_HEALTH_AGE_MS / 1000, Math.floor(quota.validUntil / 1000));
        if (deadlineS <= time) return 'held';
        // The observed provider deployment/account also becomes part of the
        // D1 grant binding; a current packet cannot stand in for a new route.
        routeBinding = await sha256(JSON.stringify(['office.resource-route.v1', approved.accountScope,
            approved.deploymentId, approved.poolId, approved.nodeId, request.bindingSha256]));
    } catch {
        return 'held'; // No accounting write or outbound request has happened.
    }
    return authorizeBoundCloudDispatch(db,{...request,bindingSha256:routeBinding,deadlineS},{enabled,clock});
}
