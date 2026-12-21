import getBackendUrl from '@/utils/getBackendUrl';
/** Read or update the current owner's tenant knowledge risk setting. */
export default async function getKnowledgeSettings(): Promise<{ knowledge_risk_threshold: number; timezone: string }> {
	const response = await fetch(`${getBackendUrl()}/tenant/knowledge-settings`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось загрузить или сохранить настройки знаний') }
	return await response.json();
}
