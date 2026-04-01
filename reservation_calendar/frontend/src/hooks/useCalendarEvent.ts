import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';
import { ICalendar } from '~/types/event';
import { ISimulator } from './useSimulators';

export interface ISimulatorCalendar {
    simulator: ISimulator;
    calendar: ICalendar | null;
    has_calendar: boolean;
}

export function useCalendarEvent(slug: string) {
    return useQuery<ICalendar | null>({
        queryKey: ['slug', slug],
        queryFn: async () => {
            const url = `/calendar/${slug}`;
            const data: ICalendar = await httpClient(url);
            return data;
        },
        retry: 1, // Fail faster for debugging
        enabled: !!slug,
    });
} 

export function useSimulatorCalendar(simId: number) {
    return useQuery<ISimulatorCalendar | null>({
        queryKey: ['simulator-calendar', simId],
        queryFn: async () => {
            const url = `/simulators/${simId}`;
            const data: ISimulatorCalendar = await httpClient(url);
            return data;
        },
        retry: 1,
        enabled: !!simId,
    });
}
