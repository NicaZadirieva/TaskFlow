export interface WorkSchedule {
	strategy: 'interval' | 'daily_norm';
	start: string;
	end: string;
	daily_hours: string | number;
	timezone?: string | null;
}

export const defaultWorkSchedule: WorkSchedule = {
	strategy: 'interval',
	start: '09:00',
	end: '18:00',
	daily_hours: 8,
	timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
};
