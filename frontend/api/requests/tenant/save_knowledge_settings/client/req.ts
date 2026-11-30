import getBackendUrl from '@/utils/getBackendUrl';
/** Read or update the current owner's tenant knowledge risk setting. */
export default async function saveKnowledgeSettings(threshold: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/tenant/knowledge-settings`, { method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ knowledge_risk_threshold: threshold }) });
	if (!response.ok) { throw new Error('Не удалось загрузить или сохранить настройки знаний') }

}
