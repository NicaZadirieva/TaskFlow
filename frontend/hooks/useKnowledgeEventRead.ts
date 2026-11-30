import { useMutation, useQueryClient } from '@tanstack/react-query';
import readKnowledgeEvent from '@/api/requests/knowledge/read_event/client/req';

/** Acknowledge a knowledge event and refresh the unread badge. */
export default function useKnowledgeEventRead() {
	const client = useQueryClient();
	return useMutation({ mutationFn: readKnowledgeEvent, onSuccess: async () => {
		await client.invalidateQueries({ queryKey: ['knowledge-events'] });
	} });
}
