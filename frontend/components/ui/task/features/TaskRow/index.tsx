'use client';
import TaskKnowledgeButton from '@/components/ui/knowledge/features/TaskKnowledgeButton';

import {
	FileTextOutlined,
	PictureOutlined,
	PlusOutlined
} from '@ant-design/icons';
import { Badge, Button, Card, Popover, Space, Tag, Typography } from 'antd';
import { useMemo, useState } from 'react';
import styles from './index.module.css';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import AddAssigneeForm from '@/components/ui/assignees/features/AddAssigneeForm';
import { Executor } from '@/entities/executor.interface';
import { Task } from '@/entities/task.interface';
import { TenantRole } from '@/api/types/user.types';
import FailedEstimation from '../FailedEstimation';
import cn from 'classnames';
import TaskAssignee from '../../../assignees/features/TaskAssignee';
import AssigneeRemoval from '../../../assignees/features/RemoveAssigneeModal';
import ViewAssignees from '../../../assignees/features/ViewAssignees';
import TimeCostsEditor from '../../../assignees/features/UpdateTimeCostModal';
import {
	DividerWithMargins,
	GithubClickableTag,
	PriorityBadge,
	StatusTag,
	TooltipWithText
} from '../../../shared';
import ShowDescription from '../ShowDescription';
import ShowImages from '../ShowImages';
import { User } from '@/entities/user.interface';
import GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { useRemoveAssignee } from '@/hooks/useRemoveAssignee';
import { useAddAssignee } from '@/hooks/useAddAssignee';
import { useReassignAssignee } from '@/hooks/useReassignAssignee';
import { useTaskStatus } from '@/hooks/useTaskStatus';

const { Text } = Typography;

export default function TaskRow({
	task,
	currentUser
}: {
	task: Task;
	users: User[];
	currentUser: GetCurrentUserResponse;
}) {
	const router = useRouter();
	const canManageAssignees = currentUser.role === TenantRole.OWNER;
	const statusControl = useTaskStatus(task, currentUser);
	const [showTimeEditor, setShowTimeEditor] = useState<boolean>(false);
	const showTimeCostsEditor = () => setShowTimeEditor(true);
	const hideTimeCostsEditor = () => setShowTimeEditor(false);

	const [showDesc, setShowDesc] = useState(false);
	const showDescModal = () => setShowDesc(true);
	const hideDescModal = () => setShowDesc(false);

	const [showImages, setShowImages] = useState(false);
	const showImagesModal = () => setShowImages(true);
	const hideImagesModal = () => setShowImages(false);

	const currentAssignee = task.assignees.filter(
		(a) => a.userId === currentUser.user_id && !a.removed && a.isActive
	)[0];
	const isDescriptionLong = !!task.description && task.description.length > 180;

	const [removing, setRemoving] = useState<Executor | null>(null);
	const [adding, setAdding] = useState(false);

	const activeCount = useMemo(
		() => task.assignees.filter((a) => !a.removed).length,
		[task.assignees]
	);
	const removedCount = task.assignees.length - activeCount;

	const removeAssigneeMutation = useRemoveAssignee({ taskId: task.id });
	const addAssigneeMutation = useAddAssignee({
		taskId: task.id,
		version: task.version
	});
	const reassignAssigneeMutation = useReassignAssignee({ taskId: task.id });

	const addAssignee = (a: Executor) => addAssigneeMutation.mutate(a);
	const removeAssignee = (a: Executor) => removeAssigneeMutation.mutate(a);
	const undoRemove = (a: Executor) => reassignAssigneeMutation.mutate(a);

	const timeOver =
		task.hours.fact &&
		task.hours.planned &&
		task.hours.fact > task.hours.planned;
	const budgetOver =
		task.budget.fact &&
		task.budget.planned &&
		task.budget.fact > task.budget.planned;
	const isOver = timeOver || budgetOver;

	return (
		<>
			<Card
				hoverable
				onClick={(event) => {
					const target = event.target;
					if (
						!(target instanceof Element) ||
						!event.currentTarget.contains(target) ||
						target.closest(
							'a, button, input, select, textarea, [role="button"], [role="combobox"], [role="option"], [data-stop-card-click], .ant-select, .ant-tag'
						) ||
						window.getSelection()?.toString()
					) {
						return;
					}
					router.push(`/task/${task.id}`);
				}}
				className={cn(styles.cardActions)}
				classNames={{ body: cn(styles['custom-card-body'], styles.cardBody) }}

				actions={[
					<Button
						key="log"
						type="link"
						data-stop-card-click
						onClick={showTimeCostsEditor}
					>
						Изменить свои часы
					</Button>,
					task.projectId != null && (canManageAssignees || (currentAssignee?.isActive && !currentAssignee.removed)) ? <TaskKnowledgeButton key="knowledge" taskId={task.id} projectId={task.projectId} scope={`${currentUser.tenant_id}:${currentUser.user_id}`} /> : null
				]}
			>
				<div className={styles.left}>
					{isOver == true && (
						<>
							<Tag color={'error'}>Просрочка</Tag>
							<DividerWithMargins />
						</>
					)}
					<div className={styles['priority-status__wrapper']}>
						<div className={styles.priority__wrapper}>
							<PriorityBadge priority={task.priority} />
							{(task.missingKnowledgeCount ?? 0) > 0 && <Tag color="orange">Недостаток данных: {task.missingKnowledgeCount}</Tag>}
							{task.knowledgeHighRisk && <Tag color="error">Высокий риск: недостаток данных ({task.missingKnowledgeCount})</Tag>}
						</div>
						<StatusTag status={task.status} {...statusControl} />
						<FailedEstimation
							taskId={task.id}
							failed={task.estimationFailed}
							role={currentUser.role}
						/>
					</div>
					<Space orientation="vertical" className={styles.content}>
						<Space
							orientation="horizontal"
							size="middle"
							className={styles.header}
						>
							<Link href={`/task/${task.id}`}>
								<TooltipWithText text={task.title} />
							</Link>
							{task.projectId && (
								<Link href={`/projects/${task.projectId}`}>
									<Button type="primary">К проекту</Button>
								</Link>
							)}
						</Space>
						<Space
							orientation="horizontal"
							size={'medium'}
							className={styles.attachments}
						>
							{task.description && isDescriptionLong && (
								<Button
									type="link"
									size="small"
									data-stop-card-click
									className={styles.description__btn}
									onClick={showDescModal}
								>
									<FileTextOutlined />
									Открыть описание
								</Button>
							)}
							<div className={styles.imagesButtonWrapper}>
								<Badge
									count={task.taskImages?.length || 0}
									size="small"
									offset={[-2, 2]}
								>
									<Button
										onClick={showImagesModal}
										disabled={!task.taskImages || task.taskImages?.length === 0}
									>
										<PictureOutlined />
										Изображения
									</Button>
								</Badge>
							</div>
						</Space>
					</Space>
					{task.tags && task.tags.length > 0 && (
						<div className={styles.labels}>
							{task.tags.slice(0, 4).map((tag) => {
								return (
									<GithubClickableTag
										key={tag.name}
										githubLabel={tag}
										onSelect={() => {
											/**TODO: сделать фильтр */
										}}
									/>
								);
							})}
							{task.tags.length >= 4 && (
								<Popover
									trigger="click"
									content={
										<div className={styles.popoverContent}>
											{task.tags.slice(4).map((tag) => (
												<GithubClickableTag
													key={tag.name}
													githubLabel={tag}
													onSelect={() => {
														/**TODO: сделать фильтр */
													}}
												/>
											))}
										</div>
									}
								>
									<Tag className={styles.moreTag}>
										+{task.tags.slice(4).length}
									</Tag>
								</Popover>
							)}
						</div>
					)}
				</div>
				<div className={styles.right}>
					{currentUser.role === TenantRole.TEAM &&
					task.assignees.length === 0 ? (
							<Text aria-label="Количество исполнителей">Нет исполнителей</Text>
						) : (
							<div className={styles.assigneesHeading}>
								<Text type="secondary" className={styles.assigneesTitle}>
									Исполнители
								</Text>
								<Space size={6} align="center">
									<Text strong className={styles.activeCount}>
										{activeCount}
									</Text>
									<Text
										className={cn(styles.removedCount, {
											[styles.hidden]: removedCount === 0
										})}
									>
										−{removedCount || 0}
									</Text>
									{canManageAssignees && (
										<Button
											type="link"
											size="small"
											onClick={() => setAdding(true)}
											className={styles.addAssigneeButton}
										>
											<PlusOutlined className={styles.addIcon} />
											добавить
										</Button>
									)}
								</Space>
							</div>
						)}
					{task.assignees.length > 0 && (
						<div className={cn(styles.scrollArea, styles.assigneesScrollArea)}>
							{currentUser.role === TenantRole.TEAM ? (
								<ViewAssignees assignees={task.assignees} />
							) : (
								<Space
									orientation="vertical"
									size={4}
									className={styles.assigneeList}
								>
									{task.assignees.map((assignee) => {
										return (
											<TaskAssignee
												key={assignee.id}
												assignee={assignee}
												canEdit={canManageAssignees}
												onChoose={(assignee) => setRemoving(assignee)}
												onUndo={(assignee) => undoRemove(assignee)}
											/>
										);
									})}
								</Space>
							)}
						</div>
					)}
				</div>
			</Card>
			<TimeCostsEditor
				open={showTimeEditor}
				taskId={task.id}
				assignee={currentAssignee}
                assignees={task.assignees.filter((entry) => entry.userId === currentUser.user_id && !entry.removed && entry.isActive)}
				taskTitle={task.title}
				onClose={() => {
					hideTimeCostsEditor();
				}}
			/>
			<ShowDescription task={task} isOpen={showDesc} onClose={hideDescModal} />
			{task.taskImages && (
				<ShowImages
					isOpen={showImages}
					onClose={hideImagesModal}
					imageUrls={task.taskImages}
				/>
			)}
			{canManageAssignees && (
				<AddAssigneeForm
					taskId={task.id}
					projectId={task.projectId}
					isOpen={adding}
					onClose={() => setAdding(false)}
					save={addAssignee}
				/>
			)}

			{canManageAssignees && removing && (
				<AssigneeRemoval
					assignee={removing}
					onClose={() => setRemoving(null)}
					isOpen={!!removing}
					onRemove={removeAssignee}
				/>
			)}
		</>
	);
}
