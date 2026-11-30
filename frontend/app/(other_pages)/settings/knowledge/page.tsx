import { Result } from 'antd';
import getCurrentUser from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { TenantRole } from '@/api/types/user.types';
import KnowledgeSettings from '@/components/ui/knowledge/features/KnowledgeSettings';

/** Restrict tenant risk configuration to the owner. */
export default async function KnowledgeSettingsPage() {
	const user = await getCurrentUser();
	if (user.role !== TenantRole.OWNER) { return <Result status="403" title="Доступ запрещён" /> }
	return <KnowledgeSettings />;
}
