import Title from 'antd/es/typography/Title';
import Paragraph from 'antd/es/typography/Paragraph';
import ProjectPicker from '@/components/ui/task/features/ProjectPicker';
import TaskAnalytics from '@/components/ui/task/widgets/TaskAnalytics';
import getProjectsServerReq from '@/api/requests/project/get_projects/server/req';
import styles from './page.module.css';

/** Shows a project chooser and analytics only for an accessible selected project. */
export default async function Home({
	searchParams
}: {
	searchParams: Promise<{ project_id?: string | string[] }>;
}) {
	const params = await searchParams;
	const projects = (await getProjectsServerReq()) ?? [];
	const projectId =
		typeof params.project_id === 'string' ? Number(params.project_id) : NaN;
	const selectedProject = projects.find((project) => project.id === projectId);
	return (
		<main>
			<header className={styles.header}>
				<Title level={1} className={styles.title}>
					Аналитика
				</Title>
				<Paragraph className={styles.description}>
					Приоритеты, сроки и затраты по выбранному проекту.
				</Paragraph>
			</header>
			<div className={styles.projectPicker}>
				{projects.length > 0 ? (
					<ProjectPicker
						key={selectedProject?.id ?? 'none'}
						projects={projects.map(({ id, name }) => ({ id, name }))}
						projectId={selectedProject?.id}
					/>
				) : (
					<Paragraph>Нет доступных проектов.</Paragraph>
				)}
			</div>
			{selectedProject ? (
				<TaskAnalytics
					projectId={selectedProject.id}
					projectName={selectedProject.name}
					projectBudget={selectedProject.budget}
				/>
			) : (
				<Paragraph>Выберите проект, чтобы посмотреть аналитику.</Paragraph>
			)}
		</main>
	);
}
