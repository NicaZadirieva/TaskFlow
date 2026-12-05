import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import getOwnKnowledgeTasks from '@/api/requests/knowledge/get_own_tasks/client/req';
import saveOwnKnowledgeTasks from '@/api/requests/knowledge/save_own_tasks/client/req';

/** Load and save personal task links, refreshing knowledge, risks and task selections. */
export default function useKnowledgeTaskLinks(projectId: number, knowledgeId: number, userId: number) {
	const client = useQueryClient();
	const router = useRouter();
	const queryKey = ['knowledge-own-tasks', projectId, knowledgeId, userId];
	const query = useQuery({ queryKey, queryFn: () => getOwnKnowledgeTasks(projectId, knowledgeId) });
	const save = useMutation({ mutationFn: (ids: number[]) => saveOwnKnowledgeTasks(projectId, knowledgeId, ids), onSuccess: async () => {
		await Promise.all([
			client.invalidateQueries({ queryKey }),
			client.invalidateQueries({ queryKey: ['knowledge', projectId] }),
			client.invalidateQueries({ queryKey: ['knowledge-activity', projectId] }),
			client.invalidateQueries({ queryKey: ['task-knowledge'] }),
			client.invalidateQueries({ queryKey: ['tasks'] }),
			client.invalidateQueries({ queryKey: ['knowledge-notifications'] })
		]);
		router.refresh();
	} });
	return { query, save };
}
