'use client';

import { createContext, useCallback, useMemo, useState, type ReactNode } from 'react';

export const TaskLoadingContext = createContext({
	loading: false,
	beginLoading: () => {},
	endLoading: () => {}
});

/** Shares task list loading state with the persistent header. */
export default function TaskLoadingProvider({ children }: { children: ReactNode }) {
	const [pending, setPending] = useState(0);
	const beginLoading = useCallback(() => setPending((count) => count + 1), []);
	const endLoading = useCallback(() => setPending((count) => Math.max(0, count - 1)), []);
	const value = useMemo(() => ({ loading: pending > 0, beginLoading, endLoading }), [pending, beginLoading, endLoading]);
	return <TaskLoadingContext.Provider value={value}>{children}</TaskLoadingContext.Provider>;
}
