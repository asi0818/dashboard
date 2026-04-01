import { useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';
import { httpClient } from '~/libs/httpClient';
import { snakeToCamel } from '~/libs/utils';
import { ITimeSlot } from '~/types/timeslot';

export function useCalendarDateSelection() {
    const queryClient = useQueryClient();

    const handleSelectDay = useCallback(async (slug: string, date: Date, simId?: number) => {
        await queryClient.prefetchQuery({
            queryKey: ['timeslots', slug, date.toISOString(), simId],
            queryFn: async () => {
                if (!date) throw new Error("Date is required");

                const year = date.getFullYear();
                const month = date.getMonth() + 1;

                const url = simId
                    ? `/simulators/${simId}/timeslots`
                    : `/time-slots/${slug}?year=${year}&month=${month}`;
                const data = await httpClient<any[]>(url);

                return snakeToCamel(data) as ITimeSlot[];
            },
        });
    }, [queryClient]);

    return { handleSelectDay };
} 