import { useMutation, UseMutationResult } from '@tanstack/react-query';
import { useNavigate } from '@tanstack/react-router';
import { httpClient } from '~/libs/httpClient';
import { IBookingDetail, IBookingPayload } from '~/types/booking';


export function useCreateBooking(slug: string, year: number, month: number, simId?: number): UseMutationResult<IBookingDetail, Error, IBookingPayload> {
    const navigate = useNavigate();

    return useMutation<IBookingDetail, Error, IBookingPayload>({
        mutationFn: async (bookingData: IBookingPayload): Promise<IBookingDetail> => {
            const url = simId ? `/simulators/${simId}/bookings` : `/bookings/${slug}`;
            const response = await httpClient<IBookingDetail>(url, {
                method: 'POST',
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                body: bookingData as any,
            });

            if (!response) {
                throw new Error('Booking creation failed');
            }

            return response;
        },
        onSuccess: () => {
            navigate({
                to: '/calendar/$slug',
                params: { slug },
                search: { year, month },
            });
        },
        onError: (error: Error) => {
            console.error('Error creating booking:', error.message);
        },
    });
} 