'use client';
import { Alert, Button, Divider, Form, Select, Spin } from 'antd';
import useKnowledgeTaskLinks from '@/hooks/useKnowledgeTaskLinks';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';

/** Let an executor attach their active project tasks from a knowledge entry. */
export default function KnowledgeTaskLinks({ projectId, knowledgeId, userId }: { projectId: number; knowledgeId: number; userId: number }) {
	const { query, save } = useKnowledgeTaskLinks(projectId, knowledgeId, userId);
	if (query.isPending) { return <Spin aria-label="Загрузка ваших задач" /> }
	if (query.isError) { return <Alert type="error" title={query.error.message} action={<Button onClick={() => void query.refetch()}>Повторить</Button>} /> }
	const selected = query.data.filter((task) => task.linked).map((task) => task.id);
	return <KnowledgeFormShell title="Связать с моими задачами">
		{query.data.length === 0 && <p>В этом проекте у вас пока нет активных назначений на задачи.</p>}
		<Form size="large" layout="vertical" key={JSON.stringify(selected)} initialValues={{ ids: selected }} onFinish={(values) => save.mutate(values.ids ?? [])}>
			<Form.Item name="ids" label="Мои задачи"><Select mode="multiple" allowClear disabled={query.data.length === 0} showSearch={{ optionFilterProp: 'label' }} options={query.data.map((task) => ({ value: task.id, label: task.title }))} /></Form.Item>
			{save.isError && <Alert type="error" title={save.error.message} />}
			{save.isSuccess && <Alert type="success" title="Связи с задачами сохранены" />}
			<Divider className={styles.formDivider} /><div className={styles.formActions}><Button htmlType="submit" type="primary" size="large" disabled={query.data.length === 0} loading={save.isPending}>Сохранить связи с задачами</Button></div>
		</Form>
	</KnowledgeFormShell>;
}
