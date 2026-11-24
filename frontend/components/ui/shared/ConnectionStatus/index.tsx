'use client';

import { Alert } from 'antd';
import useOnline from '@/hooks/useOnline';

/** Explain why cached data may be stale while the browser is offline. */
export default function ConnectionStatus() {
	const online = useOnline();
	if (online) {
		return null;
	}
	return (
		<div role="status" aria-live="polite">
			<Alert
				type="warning"
				showIcon
				title="Нет сети"
				description="Показаны сохранённые данные. Задачи и комментарии обновятся при восстановлении соединения. Для сохранения изменений нужна сеть."
			/>
		</div>
	);
}
