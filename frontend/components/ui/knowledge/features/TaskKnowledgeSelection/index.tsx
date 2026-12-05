'use client';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Divider, Form, Select, Spin } from 'antd';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import getKnowledge from '@/api/requests/knowledge/get_knowledge/client/req';
import getTaskKnowledge from '@/api/requests/knowledge/get_task_knowledge/client/req';
import saveTaskKnowledge from '@/api/requests/knowledge/save_task_knowledge/client/req';
import type { Knowledge } from '@/api/types/knowledge.types';
import KnowledgeInfo from '../KnowledgeInfo';
import useKnowledgeView from '@/hooks/useKnowledgeView';
import styles from '../../knowledge.module.css';

/** Select personal knowledge gaps and open a detailed knowledge preview. */
export default function TaskKnowledgeSelection({ taskId, projectId, scope }: { taskId: number; projectId: number; scope?: string }) {
	const client = useQueryClient();
	const viewed = useKnowledgeView(projectId);
	const router = useRouter();
	const [preview, setPreview] = useState<Knowledge | null>(null);
	const entries = useQuery({ queryKey: ['knowledge', projectId, scope], queryFn: () => getKnowledge(projectId) });
	const selection = useQuery({ queryKey: ['task-knowledge', taskId, projectId, scope], queryFn: () => getTaskKnowledge(taskId) });
	const save = useMutation({ mutationFn: (ids: number[]) => saveTaskKnowledge(taskId, ids), onSuccess: async () => {
		await Promise.all([
			client.invalidateQueries({ queryKey: ['task-knowledge', taskId] }),
			client.invalidateQueries({ queryKey: ['knowledge-notifications'] }),
			client.invalidateQueries({ queryKey: ['knowledge-activity', projectId] }),
			client.invalidateQueries({ queryKey: ['tasks'] })
		]);
		router.refresh();
	} });
	if (entries.isPending || selection.isPending) { return <Spin /> }
	if (entries.isError || selection.isError) { return <Alert type="error" title="Не удалось загрузить знания" action={<Button onClick={() => { void entries.refetch(); void selection.refetch() }}>Повторить</Button>} /> }
	return <div className={styles.selection}>
		<Form size="large" key={JSON.stringify(selection.data.knowledge_ids)} initialValues={{ ids: selection.data.knowledge_ids }} layout="vertical" onFinish={(values) => save.mutate(values.ids)}>
			<Form.Item name="ids" label="Каких знаний вам не хватает"><Select mode="multiple" allowClear options={entries.data.map((entry) => ({ value: entry.id, label: entry.title }))} /></Form.Item>
			{save.isError && <Alert type="error" title={save.error.message} />}
			{save.isSuccess && <Alert type="success" title="Недостающие знания сохранены" />}
			<Divider className={styles.formDivider} /><div className={styles.formActions}><Button size="large" type="primary" htmlType="submit" loading={save.isPending}>Сохранить недостающие знания</Button></div>
		</Form>
		<p>Просмотр знаний проекта:</p>
		<ul className={styles.knowledgeLinks}>{entries.data.map((entry) => <li key={entry.id}><a className={styles.knowledgeLink} href={`#knowledge-${entry.id}`} onClick={(event) => { event.preventDefault(); setPreview(entry); if (!entry.viewed) { viewed.mutate(entry.id) } }} aria-label={`Открыть знание: ${entry.title}`}>{entry.title}</a></li>)}</ul>
		{viewed.isError && <Alert type="error" title={viewed.error.message} />}
		<p><Link href={`/projects/${projectId}/knowledge?task=${taskId}`}>Открыть базу знаний / добавить знание или вопрос</Link></p>
		<KnowledgeInfo knowledge={preview} onClose={() => setPreview(null)} />
	</div>;
}
