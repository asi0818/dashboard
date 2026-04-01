import { httpClient } from '~/libs/httpClient';
import { IBooking, IBookingDetail, IPaginatedBookingDetail } from '~/types/booking';
import { snakeToCamel } from '~/libs/utils';

export async function getBookingsByDate(slug: string, date: { year: number; month: number }, simId?: number): Promise<IBooking[]> {
    console.log('[DEBUG] getBookingsByDate - slug:', slug, 'date:', date, 'simId:', simId);
    const url = (typeof simId === 'number' && simId > 0) 
        ? `/simulators/${simId}/bookings?year=${date.year}&month=${date.month}`
        : `/calendar/${slug}/bookings?year=${date.year}&month=${date.month}`;
    const data = await httpClient<any[]>(url);
    return snakeToCamel(data) as IBooking[];
}

export async function getMyBookings({ page = 1, pageSize = 10 }: { page?: number; pageSize?: number }): Promise<IPaginatedBookingDetail> {
    const url = `/guest-calendar/bookings?page=${page}&page_size=${pageSize}`;
    const data: IPaginatedBookingDetail = await httpClient<IPaginatedBookingDetail>(url);
    return data;
}

export async function getBooking(id: number): Promise<IBookingDetail> {
    const url = `/bookings/${id}`;
    const data: IBookingDetail = await httpClient<IBookingDetail>(url);
    return data;
}

export async function uploadBookingFile(id: number, files: FormData): Promise<IBookingDetail> {
    const url = `/bookings/${id}/upload`;
    const data: IBookingDetail = await httpClient<IBookingDetail>(url, {
        method: 'POST',
        body: files,
    });
    return data;
}

export async function cancelBooking(id: number): Promise<void> {
    const url = `/guest-bookings/${id}`;
    await httpClient<void>(url, {
        method: 'DELETE',
    });
}