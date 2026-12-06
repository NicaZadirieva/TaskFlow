import Link from 'next/link';
import { getTaskReq } from '@/api/requests';
import { TaskEditor } from '@/components/ui/task';
import { notFound } from 'next/navigation';
import RequestError from '@/api/utils/error';

import FailedEstimation from '@/components/ui/task/features/FailedEstimation';
import TaskPageParams from './TaskPageParams';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import getServerUsersReq from '@/api/requests/user/get_users/server/get_users.req';

import { TenantRole } from '@/api/types/user.types';
import TaskProjectEditor from '@/components/ui/task/features/TaskProjectEditor';
import getProjectsServerReq from '@/api/requests/project/get_projects/server/req';
import { DividerWithMargins } from '@/components/ui/shared';

function isValidTaskId(taskId: number) {
	return Number.isSafeInteger(taskId) && taskId > 0;
}
export default async function TaskPage({ params }: TaskPageParams) {
	const { id } = await params;

	const taskId = Number(id);
	if (!isValidTaskId(taskId)) {
		notFound();
	}

	const task = await getTaskReq(taskId).catch((error: unknown) => {
		if (error instanceof RequestError) {
			if (error.statusCode === 404) {
				notFound();
			}
			if (error.statusCode === 403) {
				return null;
			}
		}
		throw error;
	});

	if (!task) {
		return <p role="alert">Задача не найдена.</p>;
	}

	const user = await getCurrentUserServerReq();
	const canEdit = user.role === TenantRole.OWNER;

	const mapped = fromTaskOut(task);
	const canChangeStatus = canEdit || (
		user.role === TenantRole.TEAM && mapped.assignees.some(
			(assignee) => assignee.userId === user.user_id && assignee.isActive && !assignee.removed
		)
	);

	const [projects, users] = canEdit
		? await Promise.all([
			getProjectsServerReq(),
			getServerUsersReq().then((data) => data.users)
		])
		: [[], []];
	return (
		<>
			{canEdit && (
				<TaskProjectEditor
					taskId={mapped.id}
					projectId={mapped.projectId}
					options={projects.map(({ id, name }) => ({ value: id, label: name }))}
				/>
			)}
			<FailedEstimation
				key={mapped.id}
				taskId={mapped.id}
				failed={mapped.estimationFailed}
				role={user.role}
			/>
			<DividerWithMargins />
			{mapped.projectId != null && (canChangeStatus || user.role === TenantRole.CLIENT) && <Link href={canChangeStatus ? `/projects/${mapped.projectId}/knowledge?task=${mapped.id}` : `/projects/${mapped.projectId}/knowledge`}>База знаний проекта</Link>}
			<TaskEditor
				draftScope={`${user.tenant_id}:${user.user_id}:${user.role}`}
				key={`${mapped.id}-${mapped.version}`}
				task={mapped}
				canEdit={canEdit}
				canChangeStatus={canChangeStatus}
				showAssigneeBlock={user.role === TenantRole.OWNER || user.role === TenantRole.TEAM}
				users={users}
			/>
		</>
	);
}
