'use client';
import KnowledgeEntryForm from '../../features/KnowledgeEntryForm';

/** Expose the knowledge creation form to project widgets. */
export default function KnowledgeCreate({ projectId }: { projectId: number }) {
	return <KnowledgeEntryForm projectId={projectId} />;
}
