import type { Executor } from '@/entities/executor.interface';
import type { User } from '@/entities/user.interface';
import AddAssigneeForm from '../AddAssigneeForm';
import AssigneeRemoval from '../RemoveAssigneeModal';

/** Add or remove a draft assignment before the task is saved. */
export default function DraftAssigneeDialogs({
	projectId,
	adding,
	setAdding,
	removing,
	setRemoving,
	addAssignee,
	removeAssignee,
	users
}: {
	projectId?: number;
	adding: boolean;
	setAdding: (open: boolean) => void;
	removing: Executor | null;
	setRemoving: (assignee: Executor | null) => void;
	addAssignee: (assignee: Executor) => void;
	removeAssignee: (assignee: Executor) => void | Promise<void>;
	users: User[];
}) {
	return (
		<>
			<AddAssigneeForm
				projectId={projectId}
				isOpen={adding}
				onClose={() => setAdding(false)}
				save={addAssignee}
				users={users}
			/>

			{removing && (
				<AssigneeRemoval
					assignee={removing}
					onClose={() => setRemoving(null)}
					isOpen={!!removing}
					onRemove={removeAssignee}
				/>
			)}
		</>
	);
}
