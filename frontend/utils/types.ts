import { Task } from '@/entities/task.interface';

export type TaskWithoutCreatedBy = Omit<Task, 'createdBy'>;

export type NewTask = Omit<TaskWithoutCreatedBy, 'id'>;
export type TaskWithoutAssignees = Omit<NewTask, 'assignees'>;
