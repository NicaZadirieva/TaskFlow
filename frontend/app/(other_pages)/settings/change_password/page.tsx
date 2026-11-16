import { TenantRole } from '@/api/types/user.types';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { Result } from 'antd';
import getServerUsersReq from '@/api/requests/user/get_users/server/get_users.req';
import { ChangePasswordTable } from '@/components/ui/settings';

export default async function ChangePasswordSettingsPage() {
	const identity = await getCurrentUserServerReq();
	if (identity.role !== TenantRole.OWNER) {
		return <Result status="403" title="Доступ запрещён" />;
	}
	const { users } = await getServerUsersReq();
	const currentUser = users?.find((user) => user.id === identity.user_id);
	if (!currentUser?.is_active) {
		return <Result status="403" title="Доступ запрещён" />;
	}
	if (users) {
		return <ChangePasswordTable users={users} />;
	} else {
		return <p>Нет доступных пользователей для редактирования</p>;
	}
}
