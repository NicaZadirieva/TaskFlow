'use client';
import Link from 'next/link';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { Button, Card, Modal, Typography } from 'antd';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import TaskCreator from '@/components/ui/task/widgets/TaskCreator';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';
import styles from '../../index.module.css';
import ProjectTaskList from './ProjectTaskList';
import ClientTaskNotice from '@/components/ui/task/entities/ClientTaskNotice';

export function ProjectTasksView({
	project,
	canCreate,
	tagsOptions,
	children
}: {
	project: ProjectSummary;
	canCreate: boolean;
	tagsOptions: { value: string; label: string }[];
	children?: ReactNode;
}) {
	const [creating, setCreating] = useState(false);
	const router = useRouter();
	return (
		<main className={styles.page}>
			<Link href="/projects">
				<Button
					type="link"
					icon={<ArrowLeftOutlined />}
					className={styles.back}
				>
					Все проекты
				</Button>
			</Link>
			<Typography.Title level={2}>
				Задачи проекта «{project.name}»
			</Typography.Title>
			{canCreate && (
				<Button
					className={styles['create-task__btn']}
					type="primary"
					onClick={() => setCreating(true)}
				>
					Создать задачу
				</Button>
			)}
			{!canCreate && <ClientTaskNotice />}
			<Card>
				<ProjectTaskList tasks={project.tasks} />
			</Card>
			{children}
			<Modal
				title={`Новая задача проекта «${project.name}»`}
				open={creating}
				onCancel={() => setCreating(false)}
				footer={null}
				width={1100}
				destroyOnHidden
			>
				<TaskCreator
					fixedProjectId={project.id}
					projectOptions={[]}
					tagsOptions={tagsOptions}
					onCancel={() => setCreating(false)}
					onCreated={() => {
						setCreating(false);
						router.refresh();
					}}
				/>
			</Modal>
		</main>
	);
}
