import { IBooking, ICalendarEvent } from "~/types/booking";
import { ITimeSlot } from "~/types/timeslot";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyObject = Record<string, any>;

export function snakeToCamel(obj: AnyObject | AnyObject[]): AnyObject | AnyObject[] {
    if (Array.isArray(obj)) {
        return obj.map(v => snakeToCamel(v));
    } else if (obj !== null && obj.constructor === Object) {
        return Object.keys(obj).reduce((acc, key) => {
            const camelKey = key.replace(/_([a-z])/g, g => g[1].toUpperCase());
            acc[camelKey] = snakeToCamel(obj[key]);
            return acc;
        }, {} as AnyObject);
    }
    return obj;
}

export function camelToSnake(obj: AnyObject | AnyObject[]): AnyObject | AnyObject[] {
    if (Array.isArray(obj)) {
        return obj.map(v => camelToSnake(v));
    } else if (obj !== null && obj.constructor === Object) {
        return Object.keys(obj).reduce((acc, key) => {
            const snakeKey = key.replace(/([A-Z])/g, g => `_${g.toLowerCase()}`);
            acc[snakeKey] = camelToSnake(obj[key]);
            return acc;
        }, {} as AnyObject);
    }
    return obj;
}

export const getDaysInMonth = (date: Date) => {
    // 해당 월의 마지막 날짜를 구함
    return new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate();
};

export const getCalendarDays = (date: Date) => {
    const year = date.getFullYear();
    const month = date.getMonth();
    const daysInMonth = getDaysInMonth(date);

    // 해당 월의 1일의 요일을 구함 (0: 일요일, 1: 월요일, ...)
    const firstDayOfMonth = new Date(year, month, 1).getDay();

    // 첫 주의 빈 날짜를 0으로 채움
    const days: number[] = Array(firstDayOfMonth).fill(0);

    // 실제 날짜 추가
    for (let day = 1; day <= daysInMonth; day++) {
        days.push(day);
    }

    // 마지막 주의 남은 칸을 0으로 채움 (7의 배수가 되도록)
    const remainingDays = 7 - (days.length % 7);
    if (remainingDays < 7) {
        days.push(...Array(remainingDays).fill(0));
    }

    return days;
};


export function checkAvailableBookingDate(
    baseDate: Date,
    timeslots: ITimeSlot[],
    bookings: Array<IBooking | ICalendarEvent>,
    year: number,
    month: number,
    day: number,
    weekday: number
) {
    const isUnavailable =
    (year < baseDate.getFullYear() ||
      (year === baseDate.getFullYear() && month < baseDate.getMonth() + 1)) ||
    (year === baseDate.getFullYear() &&
      month === baseDate.getMonth() + 1 &&
      day < baseDate.getDate());

    if (isUnavailable) {
        return false;
    }

    if (timeslots.length === 0) {
        return false;
    }

    if (day === 0) {
        return false;
    }

    // 1. Get valid timeslots for this weekday
    const validTimeslots = timeslots.filter(timeslot => timeslot.weekdays.includes(weekday));
    if (validTimeslots.length === 0) return false;

    // 2. Get bookings for this date
    const dateBookings = bookings.filter((booking) => {
        const [bookingYear, bookingMonth, bookingDay] = booking.when.split("-");
        return Number(bookingYear) === year && Number(bookingMonth) === month && Number(bookingDay) === day;
    });

    if (dateBookings.length === 0) return true;

    // 3. Check if ANY valid timeslot is free (not overlapped by any booking)
    return validTimeslots.some(timeslot => {
         const [startHour, startMinute] = timeslot.startTime.split(":");
         const startTime = Number(startHour) * 60 + Number(startMinute);
         const [endHour, endMinute] = timeslot.endTime.split(":");
         const endTime = Number(endHour) * 60 + Number(endMinute);

         // Check if this specific timeslot overlaps with ANY booking
         const isBooked = dateBookings.some(booking => {
            // Skip bookings without timeSlot (e.g., Google Calendar events)
            if (!booking.timeSlot) return false;
            
            const [bookingStartHour, bookingStartMinute] = booking.timeSlot.startTime.split(":");
            const bookingStartTime = Number(bookingStartHour) * 60 + Number(bookingStartMinute);
            const [bookingEndHour, bookingEndMinute] = booking.timeSlot.endTime.split(":");
            const bookingEndTime = Number(bookingEndHour) * 60 + Number(bookingEndMinute);

            // Check overlap
            // Note: Use strictly less/greater for adjacent slots if needed, but current logic uses inclusive.
            // Adjusting to standard overlap: start1 < end2 && start2 < end1
            // But existing logic seemed to want to catch any intersection.
            // Let's use strict overlap: max(start1, start2) < min(end1, end2)
            // Or the existing logic:
            // (bookingEndTime > startTime && bookingStartTime < endTime)
            
            // Existing logic was:
            // (bookingEndTime >= startTime && bookingEndTime <= endTime) ...
            
            // Using standard overlap: 
            return Math.max(startTime, bookingStartTime) < Math.min(endTime, bookingEndTime);
         });

         return !isBooked;
    });
}