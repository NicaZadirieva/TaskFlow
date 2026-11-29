import { Select } from 'antd';
import styles from './index.module.css';
/** Choose which persisted history events to display. */
export default function TaskHistoryFilter({
	value,
	onChange
}: {
	value: string;
	onChange: (value: string) => void;
}) {
	return (
		<Select
			aria-label="Тип события"
			className={styles.filter}
			value={value}
			onChange={onChange}
			options={[
				{ value: 'all', label: 'Все события' },
				{ value: 'status', label: 'Статусы' },
				{ value: 'hours_added', label: 'Добавленные часы' },
				{ value: 'hours_corrected', label: 'Исправления часов' },
				{ value: 'planned_hours_review', label: 'Согласование плановых часов' },
				{ value: 'assignments', label: 'Исполнители' },
				{ value: 'estimation_failed', label: 'Оценки' }
			]}
		/>
	);
}
