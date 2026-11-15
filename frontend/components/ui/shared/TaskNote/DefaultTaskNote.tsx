import TaskNote from './index';

export const DefaultTaskNote = () => (
	<TaskNote
		note={{
			kind: 'info',
			label: 'Замечаний нет',
			text: 'Все хорошо'
		}}
	/>
);
