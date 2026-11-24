'use client';
import {
	onlineManager,
	QueryClient,
	QueryClientProvider
} from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import ConnectionStatus from '@/components/ui/shared/ConnectionStatus';

export function Providers({ children }: { children: React.ReactNode }) {
	const [client] = useState(
		() =>
			new QueryClient({
				defaultOptions: {
					queries: {
						staleTime: 2_000,
						refetchOnWindowFocus: true,
						retry: 1,
						refetchOnMount: false
					}
				}
			})
	);
	useEffect(() => {
		onlineManager.setOnline(navigator.onLine);
		const reconnect = () => {
			onlineManager.setOnline(true);
			void client.invalidateQueries({ queryKey: ['tasks'] });
			void client.invalidateQueries({ queryKey: ['task-activity'] });
		};
		window.addEventListener('online', reconnect);
		return () => window.removeEventListener('online', reconnect);
	}, [client]);
	return (
		<QueryClientProvider client={client}>
			<ConnectionStatus />
			{children}
		</QueryClientProvider>
	);
}
