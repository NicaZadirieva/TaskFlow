import getAllGithubLabelsReq from '@/api/requests/github_label/server/get_all.req';
import getProjectsServerReq from '@/api/requests/project/get_projects/server/req';
import { TaskCreator } from '@/components/ui/task';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { TenantRole } from '@/api/types/user.types';
import ClientTaskNotice from '@/components/ui/shared/ClientTaskNotice';

export default async function AddTaskPage() {
	const user = await getCurrentUserServerReq();
	if (user.role === TenantRole.CLIENT) {
		return <ClientTaskNotice backlog={false} />;
	}
	const tagsOptions = await getAllGithubLabelsReq();
	const projects = await getProjectsServerReq();

	return (
		<TaskCreator
			draftScope={`${user.tenant_id}:${user.user_id}:${user.role}`}
			canAssign={user.role === TenantRole.OWNER}
			projectOptions={projects.map(({ id, name }) => ({
				value: id,
				label: name
			}))}
			tagsOptions={tagsOptions.map((tag) => {
				return {
					value: tag.name,
					label: tag.name
				};
			})}
		/>
	);
}
