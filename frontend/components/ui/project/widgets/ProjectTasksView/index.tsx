'use client';
import Link from 'next/link';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { Button, Card, Modal, Typography } from 'antd';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import TaskCreator from '@/components/ui/task/entities/TaskCreator';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';
import styles from '../../index.module.css';
import ProjectTaskList from '../../entities/ProjectTaskList';
import ClientTaskNotice from '@/components/ui/shared/ClientTaskNotice';

export function ProjectTasksView({
	project,
	draftScope,
	canCreate,
	canAssign = false,
	tagsOptions,
	children
}: {
	project: ProjectSummary;
	draftScope?: string;
	canCreate: boolean;
	canAssign?: boolean;
	tagsOptions: { value: string; label: string }[];
	children?: ReactNode;
}) {
	const [creating, setCreating] = useState(false);
	const [selection, setSelection] = useState<{
		projectId: number;
		ids: number[];
	}>({ projectId: project.id, ids: [] });
	const [appliedSelection, setAppliedSelection] = useState(selection);
	const excludedTaskIds =
		selection.projectId === project.id ? selection.ids : [];
	const appliedIds =
		appliedSelection.projectId === project.id ? appliedSelection.ids : [];
	const excludedEstimate = project.tasks
		.filter((task) => appliedIds.includes(task.id))
		.reduce(
			(total, task) => total + Number(task.preliminary_estimate ?? 0),
			0
		);
	const estimate = Number(
		(Number(project.preliminary_estimate) - excludedEstimate).toFixed(2)
	);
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
			<Card title="Клиенты проекта">
				{(['primary', 'secondary'] as const).map((importance) => (
					<div key={importance}>
						{canCreate && (
							<Typography.Title level={4}>
								{importance === 'primary' ? 'Главные' : 'Второстепенные'}
							</Typography.Title>
						)}
						{(project.clients ?? [])
							.filter((entry) => entry.importance === importance)
							.map((entry) => (
								<div key={entry.user_id}>
									<Typography.Text strong>{entry.name}</Typography.Text>
									{entry.job_title && (
										<Typography.Paragraph>
											Должность: {entry.job_title}
										</Typography.Paragraph>
									)}
									{entry.contact_topics && (
										<Typography.Paragraph>
											По каким вопросам обращаться: {entry.contact_topics}
										</Typography.Paragraph>
									)}
									{entry.phone && (
										<Typography.Paragraph>
											Телефон: {entry.phone}
										</Typography.Paragraph>
									)}
									{entry.contact_time && (
										<Typography.Paragraph>
											Время для связи: {entry.contact_time}
										</Typography.Paragraph>
									)}
								</div>
							))}
					</div>
				))}
			</Card>
			<Card title="Предварительная оценка">
				<Typography.Paragraph>
					{estimate.toLocaleString('ru-RU')} ₽
				</Typography.Paragraph>
				<Typography.Text type="secondary">
					Сумма плановых часов × ставка исполнителя по доступным задачам,
					включая историю назначений. Назначения без ставки или плановых часов
					не увеличивают сумму. Это предварительная оценка, не итоговый счёт.
				</Typography.Text>
				<Typography.Paragraph>
					Отметьте задачи, которые нужно исключить из оценки, и нажмите
					«Пересчитать стоимость». Выбор действует только на этой странице.
				</Typography.Paragraph>
				<Button
					onClick={() =>
						setAppliedSelection({
							projectId: project.id,
							ids: [...excludedTaskIds]
						})
					}
				>
					Пересчитать стоимость
				</Button>
			</Card>
			<Card>
				<ProjectTaskList
					tasks={project.tasks}
					excludedTaskIds={excludedTaskIds}
					onExclusionChange={(taskId, excluded) => {
						setSelection({
							projectId: project.id,
							ids: excluded
								? [...excludedTaskIds, taskId]
								: excludedTaskIds.filter((id) => id !== taskId)
						});
					}}
				/>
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
					draftScope={draftScope}
					canAssign={canAssign}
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
