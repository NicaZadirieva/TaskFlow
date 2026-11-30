'use client';
import { Button, Card, Form, message } from 'antd';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import ProjectClientsForm from '../../entities/ProjectClientsForm';
import saveProjectClients from '@/api/requests/project/save_clients/client/req';
import type { ProjectClient } from '@/api/requests/project/create_project/types';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';

/** Let the owner maintain client importance and contact details for a project. */
export default function ProjectClientsEditor({ project, options }: { project: ProjectSummary; options: { value: number; label: string }[] }) {
	const [saving, setSaving] = useState(false);
	const [messageApi, contextHolder] = message.useMessage();
	const router = useRouter();
	return <Card title="Клиенты проекта">{contextHolder}
		<Form layout="vertical" initialValues={{ clients: project.clients ?? [] }} onFinish={async (values: { clients: ProjectClient[] }) => {
			setSaving(true);
			try { await saveProjectClients(project.id, values.clients ?? []); messageApi.success('Клиенты сохранены'); router.refresh() }
			catch (error) { messageApi.error(error instanceof Error ? error.message : 'Не удалось сохранить клиентов') }
			finally { setSaving(false) }
		}}>
			<ProjectClientsForm options={options} />
			<Button type="primary" htmlType="submit" loading={saving}>Сохранить клиентов</Button>
		</Form>
	</Card>;
}
