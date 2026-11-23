import { InputNumber, Modal, Space } from 'antd';
import type { TaskActivity } from '@/api/types/task-activity.types';
/** Confirm a permitted hours correction while preventing concurrent saves. */
export default function CorrectActivityHours({
	editing,
	onClose,
	saving,
	hours,
	onHoursChange,
	onSave
}: {
	editing: TaskActivity | null;
	onClose: () => void;
	saving: boolean;
	hours: number | null;
	onHoursChange: (hours: number | null) => void;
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
			okButtonProps={{ disabled: hours === null || hours < 0 }}
			cancelButtonProps={{ disabled: saving }}
		>
			<Space.Compact>
				<InputNumber
					aria-label="Исправленное количество часов"
					min={0}
					max={9999.99}
					precision={2}
					value={hours}
					onChange={onHoursChange}
					disabled={saving}
				/>
			</Space.Compact>
		</Modal>
	);
}
