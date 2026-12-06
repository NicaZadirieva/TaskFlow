'use client';
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Alert, Button, Input, Spin } from 'antd';
import Link from 'next/link';
import getKnowledge from '@/api/requests/knowledge/get_knowledge/client/req';
import getKnowledgeActivity from '@/api/requests/knowledge/get_activity/client/req';
import getProjectKnowledgeNeeds from '@/api/requests/knowledge/get_project_needs/client/req';
import type { KnowledgeContext } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import KnowledgeEntry from '../../entities/KnowledgeEntry';
import KnowledgeCreate, { ProjectQuestionComposer } from '../../entities/KnowledgeCreate';
import KnowledgeEventHistory from '../../entities/KnowledgeEventHistory';
import styles from '../../knowledge.module.css';

/** Show the project knowledge base, also usable while executing a task. */
export default function ProjectKnowledge(context: KnowledgeContext) {
	const [status, setStatus] = useState<'all' | 'open' | 'resolved'>('all');
	const [search, setSearch] = useState('');
	const [activityPage, setActivityPage] = useState(1);
	const [activityPageSize, setActivityPageSize] = useState(20);
	const query = useQuery({ queryKey: ['knowledge', context.projectId, context.userId, context.role], queryFn: () => getKnowledge(context.projectId) });
	const activityOffset = (activityPage - 1) * activityPageSize;
	const events = useQuery({ queryKey: ['knowledge-activity', context.projectId, activityPageSize, activityOffset], queryFn: () => getKnowledgeActivity(context.projectId, activityPageSize, activityOffset) });
	const needs = useQuery({ queryKey: ['knowledge-needs', context.projectId], queryFn: () => getProjectKnowledgeNeeds(context.projectId), enabled: context.role !== TenantRole.CLIENT });
	const entries = useMemo(() => (query.data ?? []).filter((entry) => {
		const matchesStatus = status === 'all' || (status === 'open'
			? entry.questions.some((question) => !question.resolved)
			: entry.questions.length > 0 && entry.questions.every((question) => question.resolved));
		const normalizedSearch = search.trim().toLocaleLowerCase();
		const matchesSearch = !normalizedSearch || `${entry.title} ${entry.description} ${entry.questions.map((question) => `${question.text} ${question.answers.map((answer) => answer.text).join(' ')}`).join(' ')}`.toLocaleLowerCase().includes(normalizedSearch);
		return matchesStatus && matchesSearch;
	}), [query.data, search, status]);
	const openQuestionCount = (entry: NonNullable<typeof query.data>[number]) => entry.questions.filter((question) => !question.resolved).length;
	const filterLabels = { all: 'Все', open: 'Открытые', resolved: 'Решённые' };
	return <section className={styles.page} aria-label="Знания проекта">
		<header className={styles.pageHeader}>
			<div><h1>Знания проекта</h1><p>Полезные материалы, вопросы и ответы команды</p></div>
			{context.role !== TenantRole.CLIENT && <KnowledgeCreate projectId={context.projectId} />}
		</header>
		<div className={styles.toolbar}>
			<Input.Search aria-label="Поиск по материалам и вопросам" placeholder="Поиск по материалам и вопросам…" value={search} onChange={(event) => setSearch(event.target.value)} allowClear />
			<div className={styles.segmented} role="group" aria-label="Фильтр вопросов">
				{(['all', 'open', 'resolved'] as const).map((value) => <Button key={value} type={status === value ? 'primary' : 'text'} aria-pressed={status === value} onClick={() => setStatus(value)}>{filterLabels[value]}</Button>)}
			</div>
			<Button onClick={() => { setSearch(''); setStatus('all') }}>Сбросить фильтры</Button>
		</div>
		{context.role !== TenantRole.CLIENT && query.isSuccess && query.data.some((entry) => !entry.is_archived) && <ProjectQuestionComposer projectId={context.projectId} taskId={context.taskId} knowledgeOptions={query.data.filter((entry) => !entry.is_archived).map(({ id, title }) => ({ id, title }))} />}
		{context.taskId && <p>Новые вопросы будут связаны с задачей #{context.taskId}.</p>}
		{query.isPending && <Spin />}
		{query.isError && <Alert type="error" title="Не удалось загрузить базу знаний" action={<Button onClick={() => void query.refetch()}>Повторить</Button>} />}
		{query.data?.length === 0 && <p>Знаний пока нет. Укажите, какой информации не хватает для работы.</p>}
		{query.isSuccess && entries.length === 0 && query.data.length > 0 && <p>{search ? 'По запросу ничего не найдено.' : 'В этом фильтре нет вопросов.'}</p>}
		{query.isSuccess && <section aria-label="Материалы проекта"><h2 className={styles.sectionTitle}>Материалы проекта</h2><div className={styles.knowledgeGrid}>{entries.map((entry) => <KnowledgeEntry key={entry.id} entry={entry} context={context} openQuestionCount={openQuestionCount(entry)} showQuestionForm={false} />)}</div></section>}
		{context.role !== TenantRole.CLIENT && <section className={styles.needsSection}><h2>Что нужно для задач</h2>{needs.isPending && <Spin />}{needs.isError && <Alert type="error" title="Не удалось загрузить потребности" action={<Button onClick={() => void needs.refetch()}>Повторить</Button>} />}{needs.data?.length === 0 && <p>Пока нет запросов на знания.</p>}{needs.data?.map((need) => <div key={`${need.user_id}:${need.task_id}:${need.knowledge_id}`} className={styles.needRow}><div><Link href={`/task/${need.task_id}`} className={styles.taskLink}>#{need.task_id} · {need.task_title}</Link><Link href={`/projects/${context.projectId}/knowledge/${need.knowledge_id}`} className={styles.needKnowledgeLink}>{need.knowledge_title}</Link></div></div>)}</section>}
		<KnowledgeEventHistory events={events.data ?? []} loading={events.isPending} error={events.error} onRetry={() => void events.refetch()} page={activityPage} pageSize={activityPageSize} onPageChange={(page, pageSize) => { setActivityPage(pageSize === activityPageSize ? page : 1); setActivityPageSize(pageSize) }} hasNextPage={(events.data?.length ?? 0) === activityPageSize} />
	</section>;
}
