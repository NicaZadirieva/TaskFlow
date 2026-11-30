'use client';
import { Button, Modal } from 'antd';
import { useState } from 'react';
import TaskKnowledgeSelection from '../TaskKnowledgeSelection';

/** Open knowledge selection and previews directly from a task card. */
export default function TaskKnowledgeButton({ taskId, projectId, scope }: { taskId: number; projectId: number; scope?: string }) {
	const [open, setOpen] = useState(false);
	return <>
		<Button data-stop-card-click onClick={(event) => { event.stopPropagation(); setOpen(true) }}>Недостающие знания</Button>
		<Modal title="Знания для задачи" open={open} onCancel={() => setOpen(false)} footer={null} destroyOnHidden>
			{open && <TaskKnowledgeSelection taskId={taskId} projectId={projectId} scope={scope} />}
		</Modal>
	</>;
}
