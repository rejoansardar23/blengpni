<script lang="ts">
	import { onMount } from 'svelte';

	export interface Batch1Record {
		id: string;
		tenant_id: string;
		actor_id: string;
		idempotency_key: string;
		status: string;
		version: number;
		payload: Record<string, unknown>;
		result: Record<string, unknown>;
		audit_checksum: string;
		degraded: boolean;
		latency_ms: number;
		created_at: string;
		updated_at: string;
	}

	interface VerifyResult {
		id: string;
		valid: boolean;
		stored_checksum: string;
		computed_checksum: string;
	}

	export let featureId: string;
	export let title: string;
	export let endpoint: string;
	export let aliasEndpoint: string;
	export let defaultPayload: Record<string, unknown>;
	export let updatePayloadBuilder: (record: any) => Record<string, unknown>;

	let tokenInput = '';
	let payloadText = JSON.stringify(defaultPayload, null, 2);
	let idempotencyKey = generateIdempotencyKey();
	let useAliasEndpoint = false;

	let records: Batch1Record[] = [];
	let totalUsageUnits = 0;
	let loading = false;
	let mutating = false;
	let errorState: { status: number | null; message: string } | null = null;
	let statusNotice = '';
	let verificationById: Record<string, VerifyResult> = {};

	$: activeEndpoint = useAliasEndpoint ? aliasEndpoint : endpoint;

	function generateIdempotencyKey(): string {
		if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
			return crypto.randomUUID();
		}
		return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
	}

	function resolveToken(): string {
		const trimmed = tokenInput.trim();
		if (trimmed) {
			return trimmed;
		}
		if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') {
			return (localStorage.getItem('token') ?? '').trim();
		}
		return '';
	}

	function buildAuthHeaders(extra: Record<string, string> = {}): Record<string, string> {
		const headers: Record<string, string> = { ...extra };
		const token = resolveToken();
		if (token) {
			headers['Authorization'] = `Bearer ${token}`;
		}
		return headers;
	}

	async function parseErrorMessage(response: Response): Promise<string> {
		try {
			const data = await response.json();
			if (typeof data?.detail === 'string') {
				return data.detail;
			}
			if (data?.detail && typeof data.detail === 'object') {
				const code = data.detail.error ? `[${data.detail.error}] ` : '';
				const msg = data.detail.message ?? JSON.stringify(data.detail);
				return `${code}${msg}`;
			}
			return JSON.stringify(data);
		} catch {
			return response.statusText || 'Request failed';
		}
	}

	async function refreshList(): Promise<void> {
		loading = true;
		errorState = null;
		statusNotice = '';
		try {
			const response = await fetch(activeEndpoint, {
				method: 'GET',
				headers: buildAuthHeaders()
			});
			if (!response.ok) {
				errorState = {
					status: response.status,
					message: await parseErrorMessage(response)
				};
				return;
			}
			const data = await response.json();
			records = Array.isArray(data?.items) ? data.items : [];
			totalUsageUnits = typeof data?.total_usage_units === 'number' ? data.total_usage_units : 0;
		} catch (err) {
			errorState = {
				status: null,
				message: err instanceof Error ? err.message : 'Network error while loading records'
			};
		} finally {
			loading = false;
		}
	}

	async function handleCreate(): Promise<void> {
		errorState = null;
		statusNotice = '';

		let parsedPayload: Record<string, unknown>;
		try {
			parsedPayload = JSON.parse(payloadText);
		} catch (err) {
			errorState = {
				status: 400,
				message: `Invalid JSON payload: ${err instanceof Error ? err.message : 'parse error'}`
			};
			return;
		}

		const key = idempotencyKey.trim() || generateIdempotencyKey();
		idempotencyKey = key;

		mutating = true;
		try {
			const response = await fetch(activeEndpoint, {
				method: 'POST',
				headers: buildAuthHeaders({
					'Content-Type': 'application/json',
					'Idempotency-Key': key
				}),
				body: JSON.stringify(parsedPayload)
			});
			if (!response.ok) {
				errorState = {
					status: response.status,
					message: await parseErrorMessage(response)
				};
				return;
			}
			const data = await response.json();
			statusNotice = data?.replayed
				? `Replayed idempotent record ${data?.record?.id ?? ''}`
				: `Created record ${data?.record?.id ?? ''}`;
			idempotencyKey = generateIdempotencyKey();
			await refreshList();
		} catch (err) {
			errorState = {
				status: null,
				message: err instanceof Error ? err.message : 'Network error while creating record'
			};
		} finally {
			mutating = false;
		}
	}

	async function handleUpdate(record: Batch1Record): Promise<void> {
		errorState = null;
		statusNotice = '';
		mutating = true;
		try {
			const built = updatePayloadBuilder(record);
			const updateBody = {
				...built,
				expected_version: record.version
			};
			const response = await fetch(`${activeEndpoint}/${encodeURIComponent(record.id)}`, {
				method: 'PUT',
				headers: buildAuthHeaders({
					'Content-Type': 'application/json'
				}),
				body: JSON.stringify(updateBody)
			});
			if (!response.ok) {
				errorState = {
					status: response.status,
					message: await parseErrorMessage(response)
				};
				return;
			}
			const data = await response.json();
			statusNotice = `Updated record ${record.id} to v${data?.record?.version ?? record.version + 1}`;
			await refreshList();
		} catch (err) {
			errorState = {
				status: null,
				message: err instanceof Error ? err.message : 'Network error while updating record'
			};
		} finally {
			mutating = false;
		}
	}

	async function handleVerify(record: Batch1Record): Promise<void> {
		errorState = null;
		statusNotice = '';
		mutating = true;
		try {
			const response = await fetch(`${activeEndpoint}/${encodeURIComponent(record.id)}/verify`, {
				method: 'GET',
				headers: buildAuthHeaders()
			});
			if (!response.ok) {
				errorState = {
					status: response.status,
					message: await parseErrorMessage(response)
				};
				return;
			}
			const data: VerifyResult = await response.json();
			verificationById = {
				...verificationById,
				[record.id]: data
			};
			statusNotice = data.valid
				? `Checksum verified for ${record.id}`
				: `Checksum mismatch detected for ${record.id}`;
		} catch (err) {
			errorState = {
				status: null,
				message: err instanceof Error ? err.message : 'Network error while verifying checksum'
			};
		} finally {
			mutating = false;
		}
	}

	async function handleDelete(record: Batch1Record): Promise<void> {
		errorState = null;
		statusNotice = '';
		mutating = true;
		try {
			const response = await fetch(`${activeEndpoint}/${encodeURIComponent(record.id)}`, {
				method: 'DELETE',
				headers: buildAuthHeaders()
			});
			if (!response.ok) {
				errorState = {
					status: response.status,
					message: await parseErrorMessage(response)
				};
				return;
			}
			statusNotice = `Soft-deleted record ${record.id}`;
			await refreshList();
		} catch (err) {
			errorState = {
				status: null,
				message: err instanceof Error ? err.message : 'Network error while deleting record'
			};
		} finally {
			mutating = false;
		}
	}

	onMount(() => {
		if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') {
			tokenInput = localStorage.getItem('token') ?? '';
		}
		if (resolveToken()) {
			void refreshList();
		}
	});
</script>

<section
	class="rounded-xl border border-gray-200 bg-white p-5 shadow-sm dark:border-gray-800 dark:bg-gray-900"
	data-feature-id={featureId}
>
	<header class="mb-4 flex flex-wrap items-start justify-between gap-3">
		<div>
			<div class="flex items-center gap-2">
				<span
					class="rounded bg-indigo-100 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-200"
				>
					{featureId}
				</span>
				<h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">{title}</h2>
			</div>
			<p class="mt-1 font-mono text-xs text-gray-500 dark:text-gray-400">
				Active endpoint: {activeEndpoint}
			</p>
		</div>

		<div class="flex flex-wrap items-center gap-2">
			<span
				class="rounded-md bg-gray-100 px-2.5 py-1 font-mono text-xs text-gray-700 dark:bg-gray-800 dark:text-gray-300"
				data-testid="total-usage-units"
			>
				total_usage_units: {totalUsageUnits}
			</span>
			<label class="flex items-center gap-1.5 text-xs text-gray-600 dark:text-gray-300">
				<input type="checkbox" bind:checked={useAliasEndpoint} />
				Use alias route
			</label>
			<button
				type="button"
				class="rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
				disabled={loading || mutating}
				on:click={refreshList}
			>
				{loading ? 'Refreshing...' : 'Refresh'}
			</button>
		</div>
	</header>

	<div class="mb-4 grid gap-3 md:grid-cols-2">
		<label class="flex flex-col gap-1 text-xs font-medium text-gray-700 dark:text-gray-300">
			<span>Bearer Token / API Key (optional override of localStorage token)</span>
			<input
				type="password"
				bind:value={tokenInput}
				placeholder="Uses localStorage token if empty"
				class="rounded-lg border border-gray-300 bg-white px-3 py-1.5 font-mono text-xs text-gray-900 dark:border-gray-700 dark:bg-gray-950 dark:text-gray-100"
			/>
		</label>

		<div class="flex flex-col gap-1 text-xs font-medium text-gray-700 dark:text-gray-300">
			<span>Idempotency-Key</span>
			<div class="flex gap-2">
				<input
					type="text"
					bind:value={idempotencyKey}
					class="w-full rounded-lg border border-gray-300 bg-white px-3 py-1.5 font-mono text-xs text-gray-900 dark:border-gray-700 dark:bg-gray-950 dark:text-gray-100"
				/>
				<button
					type="button"
					class="shrink-0 rounded-lg border border-gray-300 px-2.5 py-1.5 text-xs text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
					on:click={() => {
						idempotencyKey = generateIdempotencyKey();
					}}
				>
					New Key
				</button>
			</div>
		</div>
	</div>

	<form class="mb-5 space-y-2" on:submit|preventDefault={handleCreate}>
		<label class="block text-xs font-medium text-gray-700 dark:text-gray-300">
			<span>Create Payload (JSON)</span>
			<textarea
				rows="6"
				bind:value={payloadText}
				class="mt-1 w-full rounded-lg border border-gray-300 bg-gray-50 p-3 font-mono text-xs text-gray-900 dark:border-gray-700 dark:bg-gray-950 dark:text-gray-100"
			></textarea>
		</label>
		<div class="flex items-center gap-2">
			<button
				type="submit"
				class="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
				disabled={loading || mutating}
			>
				{mutating ? 'Submitting...' : 'Create Record'}
			</button>
			<button
				type="button"
				class="rounded-lg border border-gray-300 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
				on:click={() => {
					payloadText = JSON.stringify(defaultPayload, null, 2);
				}}
			>
				Reset Payload
			</button>
		</div>
	</form>

	{#if errorState}
		<div
			role="alert"
			class="mb-4 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
		>
			<strong class="font-semibold">
				Error{errorState.status !== null ? ` (${errorState.status})` : ''}:
			</strong>
			<span>{errorState.message}</span>
		</div>
	{/if}

	{#if statusNotice}
		<div
			role="status"
			class="mb-4 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200"
		>
			{statusNotice}
		</div>
	{/if}

	{#if loading}
		<div
			role="status"
			class="rounded-lg border border-dashed border-gray-300 p-6 text-center text-xs text-gray-500 dark:border-gray-700 dark:text-gray-400"
		>
			Loading {featureId} records...
		</div>
	{:else if records.length === 0}
		<div
			class="rounded-lg border border-dashed border-gray-300 p-6 text-center text-xs text-gray-500 dark:border-gray-700 dark:text-gray-400"
		>
			No records yet for {featureId}. Submit a payload above or click Refresh.
		</div>
	{:else}
		<ul class="space-y-3">
			{#each records as record (record.id)}
				<li
					class="rounded-lg border border-gray-200 p-4 dark:border-gray-800 dark:bg-gray-950/50"
				>
					<div class="flex flex-wrap items-center justify-between gap-2">
						<div class="flex flex-wrap items-center gap-2">
							<span class="font-mono text-xs font-semibold text-gray-900 dark:text-gray-100">
								{record.id}
							</span>
							<span
								class="rounded bg-blue-100 px-2 py-0.5 font-mono text-xs text-blue-800 dark:bg-blue-900/40 dark:text-blue-200"
							>
								v{record.version}
							</span>
							<span
								class="rounded bg-gray-100 px-2 py-0.5 font-mono text-xs text-gray-700 dark:bg-gray-800 dark:text-gray-300"
							>
								{record.latency_ms} ms
							</span>
							{#if record.degraded}
								<span
									class="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900 dark:bg-amber-900/40 dark:text-amber-200"
									data-testid="degraded-badge"
								>
									DEGRADED
								</span>
							{/if}
						</div>

						<div class="flex flex-wrap items-center gap-2">
							<button
								type="button"
								class="rounded border border-indigo-300 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50 dark:border-indigo-700 dark:text-indigo-300 dark:hover:bg-indigo-950"
								disabled={mutating}
								on:click={() => handleUpdate(record)}
							>
								Update (v{record.version})
							</button>
							<button
								type="button"
								class="rounded border border-emerald-300 px-2.5 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-50 disabled:opacity-50 dark:border-emerald-700 dark:text-emerald-300 dark:hover:bg-emerald-950"
								disabled={mutating}
								on:click={() => handleVerify(record)}
							>
								Verify Checksum
							</button>
							<button
								type="button"
								class="rounded border border-red-300 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-700 dark:text-red-300 dark:hover:bg-red-950"
								disabled={mutating}
								on:click={() => handleDelete(record)}
							>
								Delete
							</button>
						</div>
					</div>

					<div class="mt-2 grid gap-1 font-mono text-xs text-gray-600 dark:text-gray-400">
						<div>status: {record.status}</div>
						<div class="truncate">audit_checksum: {record.audit_checksum}</div>
					</div>

					{#if verificationById[record.id]}
						<div
							class="mt-2 rounded border px-2.5 py-1.5 font-mono text-xs {verificationById[record.id]
								.valid
								? 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
								: 'border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200'}"
						>
							verify: {verificationById[record.id].valid ? 'VALID' : 'INVALID'}
						</div>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}
</section>
