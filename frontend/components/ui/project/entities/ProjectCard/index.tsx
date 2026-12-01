'use client';
import Link from 'next/link';
import { ArrowRightOutlined } from '@ant-design/icons';
import { Button, Card, Progress, Space, Tag, Typography } from 'antd';
import cn from 'classnames';
import type { ReactNode } from 'react';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';
import styles from '../../index.module.css';

/** Render a project summary and its task preview. */
export default function ProjectCard({
	project,
	now,
	children
}: {
	project: ProjectSummary;
	now: number;
	children: ReactNode;
}) {
	const remaining = project.deadline
		? new Date(project.deadline).getTime() - now
		: null;
	const urgent =
		remaining !== null && remaining >= 0 && remaining < 30 * 86400000;
	return (
		<Card
			className={cn(styles.card, { [styles.urgent]: urgent })}
			title={project.name}
			extra={urgent ? <Tag color="gold">Скоро срок</Tag> : undefined}
		>
			<Space orientation="vertical" size="middle" className={styles.content}>
				{project.description?.trim() && (
					<Typography.Paragraph className={styles.description}>
						{project.description}
					</Typography.Paragraph>
				)}
				<Space orientation="vertical" size={4}>
					<Typography.Text>
						Предварительная оценка:{' '}
						{Number(project.preliminary_estimate).toLocaleString('ru-RU')} ₽
					</Typography.Text>
					<Typography.Text>
						Бюджет: {project.budget ?? 'Не указан'}
						{project.budget != null && ' ₽'}
					</Typography.Text>
					<Typography.Text className={styles.metadataRow}>
						<span>
							Часы работ: {project.budget_hours ?? 'Не указаны'}
							{project.budget_hours != null && ' ч'}
						</span>
					</Typography.Text>
					<Typography.Text className={styles.metadataRow}>
						<span>
							Срок:{' '}
							{project.deadline
								? new Date(project.deadline).toLocaleDateString('ru-RU')
								: 'Не указан'}
						</span>
					</Typography.Text>
				</Space>
				<div>
					<Typography.Text strong>Прогресс</Typography.Text>
					<Progress percent={project.progress} />
				</div>
				<div>
					<Typography.Text strong>Задачи</Typography.Text>
					{children}
					{project.tasks.length > 5 && (
						<Typography.Text type="secondary">
							Ещё задач: {project.tasks.length - 5}
						</Typography.Text>
					)}
				</div>
				<Link href={`/projects/${project.id}`}>
					<Button
						type="primary"
						icon={<ArrowRightOutlined />}
						iconPlacement="end"
					>
						Перейти к задачам
					</Button>
				</Link>
			</Space>
		</Card>
	);
}
