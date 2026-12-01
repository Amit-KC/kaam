"use client";

import { MoreHorizontal, PackageSearch, Plus, Search } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { PaginationBar } from "@/components/feedback/pagination-bar";
import { TableRowsSkeleton } from "@/components/feedback/skeletons";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, errorMessage } from "@/lib/api";
import { formatDuration, formatPrice, plural } from "@/lib/format";
import { useAdminServices, useCategories, useDeleteService, useToggleService } from "@/lib/queries";
import type { ServiceAdmin } from "@/lib/types";
import { useSyncedInput, useUrlState } from "@/lib/use-url-state";

import { ServiceFormSheet } from "./service-form-sheet";

const PAGE_SIZE = 20;

export function AdminServicesView() {
  const url = useUrlState();
  const q = url.get("q") ?? "";
  const category = url.get("category") ?? "all";
  const status = url.get("status") ?? "all";
  const page = url.getNumber("page", 1);

  const [search, setSearch] = useSyncedInput(q, (value) => url.set({ q: value }));

  const categories = useCategories();
  const services = useAdminServices({
    q: q || undefined,
    category: category === "all" ? undefined : [category],
    is_active: status === "all" ? undefined : status === "active",
    page,
    page_size: PAGE_SIZE,
  });
  const toggle = useToggleService();
  const remove = useDeleteService();

  const [editing, setEditing] = useState<ServiceAdmin | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [deleting, setDeleting] = useState<ServiceAdmin | null>(null);

  const openForm = (service: ServiceAdmin | null) => {
    setEditing(service);
    setFormOpen(true);
  };

  const setActive = (service: ServiceAdmin, is_active: boolean) =>
    toggle.mutate(
      { id: service.id, is_active },
      {
        onSuccess: () =>
          toast.success(
            is_active ? "Service visible to customers" : "Service hidden from customers",
          ),
        onError: (error) =>
          toast.error(errorMessage(error, "Couldn't update the service. Try again.")),
      },
    );

  const confirmDelete = () => {
    if (!deleting) return;
    remove.mutate(deleting.id, {
      onSuccess: () => {
        toast.success("Service deleted");
        setDeleting(null);
      },
      onError: (error) => {
        toast.error(
          error instanceof ApiError && error.code === "service_has_bookings"
            ? error.message
            : "Couldn't delete the service. Try again.",
        );
        setDeleting(null);
      },
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-h1">Services</h1>
        <Button onClick={() => openForm(null)}>
          <Plus /> New service
        </Button>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden
          />
          <Input
            type="search"
            aria-label="Search services"
            placeholder="Search services"
            className="pl-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select
          value={category}
          onValueChange={(v) => url.set({ category: v === "all" ? null : v })}
        >
          <SelectTrigger aria-label="Category" className="w-full sm:w-52">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All categories</SelectItem>
            {(categories.data ?? []).map((c) => (
              <SelectItem key={c.id} value={c.slug}>
                {c.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={status} onValueChange={(v) => url.set({ status: v === "all" ? null : v })}>
          <SelectTrigger aria-label="Status" className="w-full sm:w-40">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Any status</SelectItem>
            <SelectItem value="active">Active</SelectItem>
            <SelectItem value="inactive">Inactive</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {services.isError ? (
        <ApiErrorBanner
          message="Couldn't load services. Check your connection and try again."
          onRetry={() => void services.refetch()}
        />
      ) : (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-md border bg-card">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead className="text-right">Price</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead className="text-right">Bookings</TableHead>
                  <TableHead>Active</TableHead>
                  <TableHead>
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {!services.data ? (
                  <TableRowsSkeleton cols={6} rows={8} />
                ) : (
                  services.data.items.map((s) => (
                    <TableRow key={s.id}>
                      <TableCell className="py-2.5">
                        <button
                          type="button"
                          onClick={() => openForm(s)}
                          className="text-left font-medium hover:underline"
                        >
                          {s.name}
                        </button>
                        <p className="text-sm text-muted-foreground">{s.category.name}</p>
                      </TableCell>
                      <TableCell className="text-right font-medium">
                        {formatPrice(s.price)}
                      </TableCell>
                      <TableCell>{formatDuration(s.duration_minutes)}</TableCell>
                      <TableCell className="text-right">{s.booking_count}</TableCell>
                      <TableCell>
                        <Switch
                          checked={s.is_active}
                          onCheckedChange={(v) => setActive(s, v)}
                          aria-label={`${s.name} visible to customers`}
                        />
                      </TableCell>
                      <TableCell className="text-right">
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              aria-label={`Actions for ${s.name}`}
                            >
                              <MoreHorizontal />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            <DropdownMenuItem onSelect={() => openForm(s)}>Edit</DropdownMenuItem>
                            <DropdownMenuItem
                              className="text-destructive focus:text-destructive"
                              onSelect={() => setDeleting(s)}
                            >
                              Delete
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
            {services.data?.items.length === 0 && (
              <EmptyState
                icon={PackageSearch}
                title="No services match"
                body="Try another search or filter, or add a new service."
                action={
                  <Button variant="secondary" onClick={() => openForm(null)}>
                    New service
                  </Button>
                }
              />
            )}
          </div>
          {services.data && (
            <PaginationBar
              page={page}
              pageSize={PAGE_SIZE}
              total={services.data.total}
              onPageChange={(p) => url.set({ page: p > 1 ? p : null })}
            />
          )}
        </div>
      )}

      <ServiceFormSheet open={formOpen} service={editing} onOpenChange={setFormOpen} />

      <AlertDialog open={!!deleting} onOpenChange={(open) => !open && setDeleting(null)}>
        <AlertDialogContent>
          {deleting && deleting.booking_count > 0 ? (
            <>
              <AlertDialogHeader>
                <AlertDialogTitle>Deactivate {deleting.name} instead?</AlertDialogTitle>
                <AlertDialogDescription>
                  This service has {plural(deleting.booking_count, "booking")}. Services with
                  bookings can&apos;t be deleted, so their history stays intact. Deactivate it to
                  hide it from customers.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Keep service</AlertDialogCancel>
                <Button
                  disabled={!deleting.is_active}
                  onClick={() => {
                    setActive(deleting, false);
                    setDeleting(null);
                  }}
                >
                  {deleting.is_active ? "Deactivate" : "Already inactive"}
                </Button>
              </AlertDialogFooter>
            </>
          ) : (
            deleting && (
              <>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete {deleting.name}?</AlertDialogTitle>
                  <AlertDialogDescription>
                    It has no bookings and will be removed from the catalogue. This can&apos;t be
                    undone.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Keep service</AlertDialogCancel>
                  <Button variant="destructive" loading={remove.isPending} onClick={confirmDelete}>
                    Delete service
                  </Button>
                </AlertDialogFooter>
              </>
            )
          )}
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
