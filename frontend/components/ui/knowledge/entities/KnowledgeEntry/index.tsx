'use client';
import { useState } from 'react';
import { Alert, Button, Modal } from 'antd';
import cn from 'classnames';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { EyeOutlined, EyeInvisibleOutlined } from '@ant-design/icons';
import Link from 'next/link';
import type { Knowledge, KnowledgeContext } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import { awaitsKnowledgeResolution } from '@/utils/knowledgePreview';
import useKnowledgeView from '@/hooks/useKnowledgeView';
import deleteKnowledge from '@/api/requests/knowledge/delete_knowledge/client/req';
import KnowledgeTaskLinks from '../../features/KnowledgeTaskLinks';
import KnowledgeEditForm from '../../features/KnowledgeEditForm';
import KnowledgeInfo from '../../features/KnowledgeInfo';
import KnowledgeQuestion from '../../features/KnowledgeQuestion';
import KnowledgeQuestionForm from '../../features/KnowledgeQuestionForm';
import styles from '../../knowledge.module.css';

/** Show a compact knowledge summary with per-user views and an expandable full form. */
export default function KnowledgeEntry({
	entry,
	context,
	openQuestionCount,
	initialExpanded = false,
	showQuestionForm = true
}: {
	entry: Knowledge;
	context: KnowledgeContext;
	openQuestionCount: number;
	initialExpanded?: boolean;
	showQuestionForm?: boolean;
}) {
	const [expanded, setExpanded] = useState(initialExpanded);
	const [preview, setPreview] = useState(false);
	const viewed = useKnowledgeView(context.projectId);
	const client = useQueryClient();
	const canManage =
		context.role === TenantRole.OWNER ||
		(context.role === TenantRole.TEAM && entry.created_by === context.userId);
	const refreshKnowledge = async () => {
		await Promise.all([
			client.invalidateQueries({ queryKey: ['knowledge', context.projectId] }),
			client.invalidateQueries({ queryKey: ['knowledge-events'] }),
			client.invalidateQueries({
				queryKey: ['knowledge-activity', context.projectId]
			}),
			client.invalidateQueries({
				queryKey: ['knowledge-needs', context.projectId]
			}),
			client.invalidateQueries({ queryKey: ['tasks'] })
		]);
	};
	const remove = useMutation({
		mutationFn: () => deleteKnowledge(context.projectId, entry.id),
		onSuccess: refreshKnowledge
	});
	const markViewed = () => {
		if (!entry.viewed && !viewed.isPending) {
			viewed.mutate(entry.id);
		}
	};
	return (
		<article
			id={`knowledge-${entry.id}`}
			className={cn(styles.entry, expanded && styles.entryExpanded)}
		>
			<div className={styles.summary}>
				<a
					href={`#knowledge-${entry.id}`}
					className={styles.summaryLink}
					onClick={(event) => {
						event.preventDefault();
						setPreview(true);
						markViewed();
					}}
				>
					<h3>{entry.title}</h3>
					<p className={styles.description}>{entry.description}</p>
				</a>
				<div className={styles.entryIndicators}>
					<span
						className={styles.badge}
						data-status={awaitsKnowledgeResolution(entry) ? 'open' : 'resolved'}
					>
						{awaitsKnowledgeResolution(entry)
							? 'Открытые вопросы'
							: 'Актуально'}
					</span>
					<span
						className={styles.viewed}
						role="img"
						aria-label={entry.viewed ? 'Просмотрено' : 'Не просмотрено'}
						title={entry.viewed ? 'Просмотрено' : 'Не просмотрено'}
					>
						{entry.viewed ? <EyeOutlined /> : <EyeInvisibleOutlined />}
					</span>
				</div>
			</div>
			<div className={styles.entryStats}>
				<span>{entry.questions.length} вопросов</span>
				<span>{openQuestionCount} открытых</span>
			</div>
			<div className={styles.entryMeta}>
				<span className={styles.author}>
					Добавил: {entry.creator.name}
					{entry.creator.role === TenantRole.OWNER && ' · OWNER'}
				</span>
				<Link
					className={styles.knowledgeLink}
					href={`/tasks?ids=${entry.task_ids.join(',') || '0'}`}
				>
					Задачи с этим знанием ({entry.task_ids.length})
				</Link>
				<Link
					className={styles.knowledgeLink}
					href={`/projects/${context.projectId}/knowledge/${entry.id}`}
				>
					Открыть страницу знания
				</Link>
				{entry.is_archived && (
					<span className={styles.badge} data-status="archived">
						В архиве
					</span>
				)}
				<Button
					type="primary"
					aria-expanded={expanded}
					aria-controls={`knowledge-form-${entry.id}`}
					onClick={() => {
						setExpanded(!expanded);
						if (!expanded) {
							markViewed();
						}
					}}
				>
					{expanded ? 'Свернуть' : 'Открыть'}
				</Button>
			</div>
			{canManage && (
				<div className={styles.entryActions}>
					<Button
						danger
						disabled={remove.isPending}
						onClick={() =>
							Modal.confirm({
								title: `Удалить материал «${entry.title}»?`,
								content:
									'Вопросы и ответы этого материала также будут удалены.',
								okText: 'Удалить',
								okButtonProps: { danger: true },
								cancelText: 'Отмена',
								onOk: () => remove.mutateAsync()
							})
						}
					>
						Удалить
					</Button>
				</div>
			)}
			{(viewed.isError || remove.isError) && (
				<Alert
					type="error"
					title={viewed.error?.message ?? remove.error?.message}
				/>
			)}
			{expanded && (
				<div id={`knowledge-form-${entry.id}`} className={styles.fullForm}>
					<KnowledgeEditForm
						key={`${entry.title}:${entry.description}`}
						entry={entry}
						canEdit={
							context.role === TenantRole.OWNER ||
							(context.role === TenantRole.TEAM &&
								entry.created_by === context.userId)
						}
					/>
					{context.role !== TenantRole.CLIENT && (
						<KnowledgeTaskLinks
							projectId={context.projectId}
							knowledgeId={entry.id}
							userId={context.userId}
						/>
					)}
					<h3>Вопросы и ответы</h3>
					{entry.questions.map((question) => (
						<KnowledgeQuestion
							key={question.id}
							question={question}
							context={context}
						/>
					))}
					{showQuestionForm && context.role !== TenantRole.CLIENT && (
						<KnowledgeQuestionForm
							projectId={context.projectId}
							knowledgeId={entry.id}
							taskId={context.taskId}
						/>
					)}
				</div>
			)}
			<KnowledgeInfo
				knowledge={preview ? entry : null}
				onClose={() => setPreview(false)}
			/>
		</article>
	);
}
