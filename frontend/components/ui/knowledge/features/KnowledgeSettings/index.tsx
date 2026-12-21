'use client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Form, Input, InputNumber, Button, Alert, Spin } from 'antd';
import { useRouter } from 'next/navigation';
import getKnowledgeSettings from '@/api/requests/tenant/get_knowledge_settings/client/req';
import saveKnowledgeSettings from '@/api/requests/tenant/save_knowledge_settings/client/req';

/** Let the tenant owner configure the unresolved-knowledge count that means high risk. */
export default function KnowledgeSettings() {
	const client = useQueryClient();
	const router = useRouter();
	const query = useQuery({ queryKey: ['knowledge-settings'], queryFn: getKnowledgeSettings });
	const save = useMutation({ mutationFn: saveKnowledgeSettings, onSuccess: async () => {
		await Promise.all([client.invalidateQueries({ queryKey: ['knowledge-settings'] }), client.invalidateQueries({ queryKey: ['tasks'] }), client.invalidateQueries({ queryKey: ['projects'] }), client.invalidateQueries({ queryKey: ['deadline-warnings'] })]);
		router.refresh();
	} });
	if (query.isPending) { return <Spin /> }
	if (query.isError) { return <Alert type="error" title={query.error.message} action={<Button onClick={() => void query.refetch()}>Повторить</Button>} /> }
	return <Form layout="vertical" key={`${query.data.knowledge_risk_threshold}:${query.data.timezone}`} initialValues={query.data} onFinish={(values) => save.mutate(values)}>
		<h1>Настройки знаний тенанта</h1>
		<p>Задача получает высокий риск при достижении порога нерешённых знаний. Знание без вопросов или с открытым вопросом считается нерешённым.</p>
		<Form.Item name="knowledge_risk_threshold" label="Порог высокого риска (количество знаний)" rules={[{ required: true, type: 'integer', min: 1, max: 200 }]}><InputNumber min={1} max={200} precision={0} /></Form.Item>
		<Form.Item name="timezone" label="Часовой пояс тенанта" rules={[{ required: true, message: 'Укажите часовой пояс IANA, например Europe/Moscow' }]}><Input placeholder="Europe/Moscow" /></Form.Item>
		{save.isError && <Alert type="error" title={save.error.message} />}
		{save.isSuccess && <Alert type="success" title="Настройки сохранены" />}
		<Button htmlType="submit" loading={save.isPending}>Сохранить настройки</Button>
	</Form>;
}
