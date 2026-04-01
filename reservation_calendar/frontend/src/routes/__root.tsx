import { useEffect } from 'react'
import { createRouter, createRootRoute, Outlet, useNavigate, redirect } from '@tanstack/react-router'
import { TanStackRouterDevtools } from '@tanstack/router-devtools'
import { z } from 'zod'

import {
    createRoute,
} from '@tanstack/react-router'
import Calendar from '../pages/calendar/Calendar'
import Login from '../pages/account/Login'
import BridgeEntry from '../pages/account/BridgeEntry'
import Home from '~/pages/main/Home'
import MyBookings from '~/pages/calendar/MyBookings'
import Booking from '~/pages/calendar/Booking'

const RootRoute = createRootRoute({
    component: () => {
        return (
            <>
                <Outlet />
                {/* <TanStackRouterDevtools /> */}
            </>
        )
    },
})

const indexRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/',
    component: Home,
})


const myBookingsRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/my-bookings',
    component: MyBookings,
    validateSearch: z.object({
        page: z.number().min(1).optional().default(() => 1),
        pageSize: z.number().min(1).optional().default(() => 10),
    }),
})


const bookingRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/booking/$id',
    component: Booking,
    params: z.object({
        id: z.string().transform<number>((val) => parseInt(val, 10)).pipe(z.number().min(1)),
    }),
})


const loginRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/login',
    component: Login,
})

const bridgeEntryRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/bridge-entry',
    component: BridgeEntry,
})


const calendarRoute = createRoute({
    getParentRoute: () => RootRoute,
    path: '/calendar/$slug',
    component: Calendar,
    params: z.object({
        slug: z.string().min(1),
    }),
    validateSearch: z.object({
        year: z.number().min(2024).optional().default(() => new Date().getFullYear()),
        month: z.number().min(1).max(12).optional().default(() => new Date().getMonth() + 1),
    }),
})

export const routeTree = RootRoute.addChildren([
    indexRoute,
    calendarRoute,
    loginRoute,
    myBookingsRoute,
    bookingRoute,
    bridgeEntryRoute,
])

export const router = createRouter({
    routeTree,
    basepath: '/'
})

declare module '@tanstack/react-router' {
    interface Register {
        router: typeof router
    }
}