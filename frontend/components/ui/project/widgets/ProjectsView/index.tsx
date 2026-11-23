'use client';
import { Col, Empty, Row, Typography } from 'antd';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';
import styles from '../../index.module.css';
import ProjectCard from '../../entities/ProjectCard';
import ProjectTaskList from '../../entities/ProjectTaskList';

export function ProjectsView({
	projects,
	now
}: {
	projects: ProjectSummary[];
	now: number;
}) {
	return (
		<main className={styles.page}>
			<div className={styles.heading}>
				<Typography.Title level={2}>Проекты</Typography.Title>
				<Typography.Text type="secondary">
					Доступные проекты и их прогресс
				</Typography.Text>
			</div>
			{projects.length === 0 ? (
				<Empty description="Нет доступных проектов" />
			) : (
				<Row gutter={[20, 20]}>
					{projects.map((project) => {
						return (
							<Col xs={24} md={12} xl={8} key={project.id}>
								<ProjectCard project={project} now={now}>
									<ProjectTaskList tasks={project.tasks} limit={5} />
								</ProjectCard>
							</Col>
						);
					})}
				</Row>
			)}
		</main>
	);
}
