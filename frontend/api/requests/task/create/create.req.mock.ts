import { CreateTaskRequest } from '@/api/dto/task/create/CreateTaskRequest';
import type CreateTaskResponse from '@/api/dto/task/create/CreateTaskResponse';

export default async function createTaskReqMock(
	task: CreateTaskRequest
): Promise<CreateTaskResponse | true> {
	void task;
	return Promise.resolve(true);
}
