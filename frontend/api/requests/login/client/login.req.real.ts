import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import RequestError from '@/api/utils/error';
import { TenantSelection } from '../login.types';

export default async function logInReqReal(
	email: string,
	password: string,
	tenantId?: number
): Promise<string | TenantSelection> {
	let res: Response;

	try {
		res = await fetch(`${getBackendUrl()}/user/login`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ email, password, tenant_id: tenantId })
		});
	} catch (e) {
		console.error('Login network error:', e);
		throw new RequestError('Ошибка сети', 'NETWORK');
	}

	if (!res.ok) {
		const message = await parseErrorMessage(res, 'Invalid credentials');
		throw new RequestError(message, res.status);
	}

	const data = await res.json();
	if (Array.isArray(data?.tenants) && data.tenants.length > 0 && data.tenants.every(
		(tenant: { tenant_id?: unknown; name?: unknown; slug?: unknown }) =>
			Number.isInteger(tenant.tenant_id) && typeof tenant.name === 'string' && typeof tenant.slug === 'string'
	)) {
		return { tenants: data.tenants };
	}
	if (typeof data?.jwt !== 'string') {
		throw new RequestError('Некорректный ответ сервера', 'INVALID_RESPONSE');
	}

	return data.jwt;
}
