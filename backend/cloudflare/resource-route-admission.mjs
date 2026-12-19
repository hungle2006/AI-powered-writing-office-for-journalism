// Staged bridge only; not imported by the serving Worker. The caller loads
// operator-pinned provider observations and the exact owner-approved route.
import {plan, MAX_HEALTH_AGE_MS, MAX_QUOTA_AGE_MS, APPWRITE_PILOT_SECONDS} from '../../services/cloud_resource_core/core.mjs';
import {sha256} from './workflow-background-model.mjs';
import {strictPatchJSON} from './workflow-revisions.mjs';

const RESOURCE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,35}$/;
const MAX_PREVIEW_BYTES = 64_000;

// Harness already commits sha256(canonical([owner, preview])) to D1.
// Take the exact approved serialized bytes, never re-stringify the preview
// in JS (numeric formatting and Unicode must agree with the owner receipt).
async function matchesPreparedRoute(request, approved, approvedPreview) {
    const claim = request.claim;
    if (!claim || typeof approvedPreview !== 'string'
        || new TextEncoder().encode(approvedPreview).length > MAX_PREVIEW_BYTES
        || await sha256(approvedPreview) !== claim.inputSha256) return false;
    const pair = strictPatchJSON(approvedPreview);
    if (!Array.isArray(pair) || pair.length !== 2 || pair[0] !== claim.ownerId) return false;
    const preview = pair[1];
    if (preview?.schema !== 'office.harness.v1' || preview.workflow_id !== claim.workflowId
        || preview.task_id !== claim.taskId || preview.request_id !== claim.requestId
        || preview.kind !== 'tool' || preview.tool !== 'statistics') return false;
    const route = preview.execution_route;
    const expected = {schema:'office.appwrite-route.v1',node_id:approved.nodeId,pool_id:approved.poolId,
        account_scope:approved.accountScope,function_id:approved.functionId,deployment_id:approved.deploymentId,
        wire_sha256:request.bindingSha256,deadline_s:request.deadlineS,max_duration_s:approved.maxDurationS,
        unit:request.unit,units:request.units};
    return route && !Array.isArray(route) && typeof route === 'object'
        && Object.keys(route).length === Object.keys(expected).length
        && Object.entries(expected).every(([key,value])=>Object.hasOwn(route,key)&&route[key]===value);
}


export async function boundedAppwriteRequest(request, {
    planning, approved, approvedPreview, clock = () => Math.floor(Date.now() / 1000),
} = {}) {
    if (!approved || approved.nodeId !== 'appwrite-01'
        || approved.poolId !== request?.poolId || approved.nodeId !== request?.nodeId
        || typeof approved.functionId !== 'string' || !RESOURCE.test(approved.functionId)
        || !Number.isSafeInteger(approved.maxDurationS) || approved.maxDurationS < 1 || approved.maxDurationS > APPWRITE_PILOT_SECONDS
        || typeof approved.deploymentId !== 'string' || !RESOURCE.test(approved.deploymentId)
        || planning?.pins?.[approved.nodeId]?.functionId !== approved.functionId
        || typeof request?.bindingSha256 !== 'string' || !/^[a-f0-9]{64}$/.test(request.bindingSha256)
        || typeof clock !== 'function') return null;
    let routeBinding, deadlineS;
    try {
        if (!await matchesPreparedRoute(request,approved,approvedPreview)) return null;
        const time = clock();
        const wanted = {capability:'statistics',unit:request.unit,units:request.units,approved};
        const decision = plan(wanted,{...planning,now:time * 1000});
        if (decision.candidates[0] !== approved.nodeId || !Number.isSafeInteger(request.deadlineS)) return null;
        // Keep the atomic grant inside both observations' validity windows,
        // even when a D1 reply or a local computation arrives late.
        const health = planning.states[approved.nodeId];
        const quota = planning.quotas[approved.poolId];
        deadlineS = Math.min(request.deadlineS, Math.floor(health.validUntil / 1000),
            Math.floor(health.observedAt / 1000) + MAX_HEALTH_AGE_MS / 1000, Math.floor(quota.validUntil / 1000),
            Math.floor(quota.observedAt / 1000) + MAX_QUOTA_AGE_MS / 1000);
        // Reserve enough time for the exact approved execution, not just
        // enough to start it. The strict boundary covers second rounding.
        if (deadlineS - time <= approved.maxDurationS) return null;
        // The observed provider deployment/account also becomes part of the
        // D1 grant binding; a current packet cannot stand in for a new route.
        routeBinding = await sha256(JSON.stringify(['office.resource-route.v1', approved.accountScope,
            approved.functionId, approved.deploymentId, approved.poolId, approved.nodeId, approved.maxDurationS, request.bindingSha256]));
    } catch {
        return null; // No accounting write or outbound request has happened.
    }
    return {...request,bindingSha256:routeBinding,deadlineS,minRunS:approved.maxDurationS};
}
