import { Input, InputNumber, Modal, Space } from 'antd';
import type { TaskActivity } from '@/api/types/task-activity.types';
/** Confirm a permitted hours correction while preventing concurrent saves. */
export default function CorrectActivityHours({
	editing,
	onClose,
	saving,
	hours,
	onHoursChange,
	localStartedAt,
	onLocalStartedAtChange,
	onSave
}: {
	editing: TaskActivity | null;
	onClose: () => void;
	saving: boolean;
	hours: number | null;
	onHoursChange: (hours: number | null) => void;
	localStartedAt: string;
	onLocalStartedAtChange: (value: string) => void;
	onSave: () => void;
}) {
	return (
		<Modal
			open={editing !== null}
			title="Поправить часы"
			okText="Сохранить"
			cancelText="Отмена"
			onCancel={() => {
				if (!saving) {
					onClose();
				}
			}}
			onOk={() => {
				if (editing) {
					onSave();
				}
			}}
			confirmLoading={saving}
			okButtonProps={{
				disabled:
					hours === null ||
					!Number.isFinite(hours) ||
					hours < 0 ||
					hours > 24 ||
					!localStartedAt
			}}
			cancelButtonProps={{ disabled: saving }}
		>
			<Space orientation="vertical">
				<label htmlFor="correct-work-start">
					Дата и время начала работы (местное время)
				</label>
				<Input
					id="correct-work-start"
					type="datetime-local"
					value={localStartedAt}
					onChange={(event) => onLocalStartedAtChange(event.target.value)}
					disabled={saving}
				/>
				<InputNumber
					aria-label="Исправленное количество часов"
					min={0}
					max={24}
					precision={2}
					value={hours}
					onChange={onHoursChange}
					disabled={saving}
				/>
			</Space>
		</Modal>
	);
}
