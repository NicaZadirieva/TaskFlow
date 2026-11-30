'use client';
import { Button, Form, Input, Select, Space } from 'antd';
import styles from './ProjectClientsForm.module.css';

/** Edit the clients and optional contact details within a project form. */
export default function ProjectClientsForm({ options }: { options: { value: number; label: string }[] }) {
	return <Form.List name="clients" rules={[{ validator: async (_, rows) => {
		const ids = (rows ?? []).map((row: { user_id?: number }) => row.user_id).filter(Boolean);
		if (new Set(ids).size !== ids.length) { throw new Error('Клиент уже добавлен') }
	} }]}>
		{(fields, { add, remove }, { errors }) => <>
			{fields.map(({ key, name, ...rest }) => <Space key={key} orientation="vertical" className={styles.client}>
				<Form.Item {...rest} name={[name, 'user_id']} label="Клиент" rules={[{ required: true, message: 'Выберите клиента' }]}>
					<Select showSearch optionFilterProp="label" options={options} placeholder="Выберите клиента" />
				</Form.Item>
				<Form.Item {...rest} name={[name, 'importance']} label="Важность" rules={[{ required: true }]}>
					<Select options={[{ value: 'primary', label: 'Главный' }, { value: 'secondary', label: 'Второстепенный' }]} />
				</Form.Item>
				<Form.Item {...rest} name={[name, 'job_title']} label="Должность"><Input maxLength={150} /></Form.Item>
				<Form.Item {...rest} name={[name, 'contact_topics']} label="По каким вопросам обращаться"><Input.TextArea maxLength={2000} rows={2} /></Form.Item>
				<Form.Item {...rest} name={[name, 'phone']} label="Телефон"><Input type="tel" maxLength={100} /></Form.Item>
				<Form.Item {...rest} name={[name, 'contact_time']} label="Время для связи"><Input maxLength={250} placeholder="Пн–Пт, 10:00–18:00 МСК" /></Form.Item>
				<Button onClick={() => remove(name)}>Удалить клиента</Button>
			</Space>)}
			<Form.ErrorList errors={errors} />
			<Form.Item><Button onClick={() => add({ importance: 'secondary' })}>Добавить клиента</Button></Form.Item>
		</>}
	</Form.List>;
}
