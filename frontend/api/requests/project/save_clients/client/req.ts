import isMockEnabled from '@/utils/isMockEnabled';
import type { ProjectClient } from '../../create_project/types';
import saveProjectClientsMock from '../req.mock';
import saveProjectClientsReal from './req.real';

/** Replace an owned project's clients; reject failed requests and demo writes. */
export default async function saveProjectClients(projectId: number, clients: ProjectClient[]): Promise<void> {
	return isMockEnabled() ? saveProjectClientsMock() : saveProjectClientsReal(projectId, clients);
}
