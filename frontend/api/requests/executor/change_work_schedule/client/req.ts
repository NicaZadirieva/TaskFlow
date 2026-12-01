import type { WorkSchedule } from '@/entities/work-schedule.interface';
import isMockEnabled from '@/utils/isMockEnabled';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import RequestError from '@/api/utils/error';

/** Saves an assignment override; null restores the specialist's profile schedule. */
export default async function changeWorkSchedule(dto: { assignment_id?: number; task_id: number; user_id: number; work_schedule: WorkSchedule | null }) {
	if (isMockEnabled()) {
		throw new Error('Настройка рабочих часов требует подключения к серверу');
	}
	const response = await fetch(`${getBackendUrl()}/executor/work-schedule`, {
		method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(dto)
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
