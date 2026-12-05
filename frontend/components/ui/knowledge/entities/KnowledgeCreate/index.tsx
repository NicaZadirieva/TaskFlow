'use client';
import KnowledgeEntryForm from '../../features/KnowledgeEntryForm';
import KnowledgeQuestionForm from '../../features/KnowledgeQuestionForm';

/** Expose the knowledge creation form to project widgets. */
export default function KnowledgeCreate({ projectId }: { projectId: number }) {
	return <KnowledgeEntryForm projectId={projectId} />;
}

/** Expose the project question composer to project widgets. */
export function ProjectQuestionComposer({ projectId, taskId, knowledgeOptions }: { projectId: number; taskId?: number; knowledgeOptions: { id: number; title: string }[] }) {
	return <KnowledgeQuestionForm projectId={projectId} taskId={taskId} knowledgeOptions={knowledgeOptions} />;
}
