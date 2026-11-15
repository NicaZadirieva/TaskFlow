import { TenantRole } from '@/api/types/user.types';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import getServerUsersReq from '@/api/requests/user/get_users/server/get_users.req';
import { ChangeHourlyRateForm } from '@/components/ui/settings';
import { Result } from 'antd';

export default async function ChangeHourlyRatePage() {
	const identity = await getCurrentUserServerReq();
	if (identity.role !== TenantRole.OWNER) {
		return <Result status="403" title="Доступ запрещён" />;
	}
	const { users } = await getServerUsersReq();
	const currentUser = users.find((user) => user.id === identity.user_id);
	if (!currentUser || !currentUser.is_active) {
		return <Result status="403" title="Доступ запрещён" />;
	}
	return <ChangeHourlyRateForm currentUser={currentUser} />;
}
