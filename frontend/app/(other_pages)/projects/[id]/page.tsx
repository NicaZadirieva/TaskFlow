import Link from 'next/link';
import ProjectAssignmentExport from '@/components/ui/project/features/ProjectAssignmentExport';
import ProjectClientsEditor from '@/components/ui/project/widgets/ProjectClientsEditor';
import getServerUsersReq from '@/api/requests/user/get_users/server/get_users.req';
import { notFound } from 'next/navigation';
import RequestError from '@/api/utils/error';
import { ProjectTasksView } from '@/components/ui/project/widgets/ProjectTasksView';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { TenantRole } from '@/api/types/user.types';
import ProjectBudgetEditor from '@/components/ui/project/widgets/ProjectBudgetEditor';
import ProjectRatesEditor from '@/components/ui/project/widgets/ProjectRatesEditor';
import ProjectQualificationEditor from '@/components/ui/project/widgets/ProjectQualificationEditor';
import ProjectOvertimeRuleEditor from '@/components/ui/project/widgets/ProjectOvertimeRuleEditor';
import getAllGithubLabelsReq from '@/api/requests/github_label/server/get_all.req';
import getProjectServerReq from '@/api/requests/project/get_project/server/req';
import styles from '@/components/ui/project/index.module.css';
import { visibleTasks } from '@/utils/visibleTasks';
import { DividerWithMargins } from '@/components/ui/shared';
import { Button } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';

function isValidProjectId(id: string) {
	return /^\d+$/.test(id);
}

export default async function ProjectTasksPage({
	params
}: {
	params: Promise<{ id: string }>;
}) {
	const { id } = await params;
	if (!isValidProjectId(id)) {
		notFound();
	}

	let project;
	try {
		project = await getProjectServerReq(id);
	} catch (error) {
		if (error instanceof RequestError && error.statusCode === 404) {
			notFound();
		}
		throw error;
	}

	const user = await getCurrentUserServerReq();
	const canCreate =
		user.role === TenantRole.OWNER || user.role === TenantRole.TEAM;
	const clientUsers =
		user.role === TenantRole.OWNER ? (await getServerUsersReq()).users : [];
	const clientOptions = clientUsers
		.filter((item) => item.role === TenantRole.CLIENT && item.isActive)
		.map(({ id, name, email }) => ({ value: id, label: `${name} (${email})` }));
	const tags = canCreate ? await getAllGithubLabelsReq() : [];

	return (
		<>
			<Link
				style={{ display: 'block' }}
				href={`/projects/${project.id}/knowledge`}
			>
				База знаний проекта
			</Link>
			<Link style={{ display: 'block' }} href="/projects">
				Все проекты
			</Link>
			<DividerWithMargins />
			<ProjectAssignmentExport projectId={project.id} />
			<DividerWithMargins />
			<ProjectTasksView
				draftScope={`${user.tenant_id}:${user.user_id}:${user.role}`}
				project={{ ...project, tasks: visibleTasks(project.tasks, user.role) }}
				canCreate={canCreate}
				canAssign={user.role === TenantRole.OWNER}
				tagsOptions={tags.map(({ name }) => ({ value: name, label: name }))}
			>
				{user.role === TenantRole.OWNER && (
					<section
						className={styles.paymentSettings}
						aria-labelledby="payment-settings-title"
					>
						<div>
							<h2 id="payment-settings-title">Почасовая оплата</h2>
							<p>
								Задайте бюджет проекта и согласуйте ставки до назначения
								специалистов на задачи.
							</p>
						</div>
						<ProjectClientsEditor project={project} options={clientOptions} />
						<ProjectBudgetEditor project={project} />
						<ProjectRatesEditor projectId={project.id} />
						<ProjectQualificationEditor projectId={project.id} />
						<ProjectOvertimeRuleEditor projectId={project.id} />
					</section>
				)}
			</ProjectTasksView>
		</>
	);
}
