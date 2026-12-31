"use client";

import { useState } from "react";
import {
  Building2,
  CheckSquare,
  ChevronRight,
  ClipboardCheck,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  PanelLeft,
  Plug,
  Users,
} from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Separator } from "@/components/ui/separator";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { ThemeToggle } from "@/components/theme-toggle";
import { initialsFromName, ROLE_LABELS } from "@/components/status-badge";
import type { CurrentUser } from "@/lib/api";
import { cn } from "@/lib/utils";

export type AppScreen =
  | "dashboard"
  | "clients"
  | "board"
  | "my-tasks"
  | "review"
  | "team"
  | "connect-mcp";

interface NavItem {
  id: AppScreen;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface AppShellProps {
  user: CurrentUser;
  screen: AppScreen;
  breadcrumbSub?: string;
  onNavigate: (screen: AppScreen) => void;
  onLogout: () => void;
  children: React.ReactNode;
}

const SCREEN_TITLES: Record<AppScreen, string> = {
  dashboard: "Dashboard",
  clients: "Clients",
  board: "Projects & Board",
  "my-tasks": "My tasks",
  review: "Review queue",
  team: "Team & Admin",
  "connect-mcp": "Connect MCP",
};

export function AppShell({
  user,
  screen,
  breadcrumbSub,
  onNavigate,
  onLogout,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const canReview =
    user.role === "admin" ||
    user.role === "ai_engineer" ||
    user.role === "associate_ai_engineer";

  const navItems: NavItem[] =
    user.role === "admin"
      ? [
          { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
          { id: "clients", label: "Clients", icon: Building2 },
          { id: "board", label: "Projects & Board", icon: FolderKanban },
          { id: "review", label: "Review queue", icon: ClipboardCheck },
          { id: "team", label: "Team & Admin", icon: Users },
          { id: "connect-mcp", label: "Connect MCP", icon: Plug },
        ]
      : canReview
        ? [
            { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
            { id: "my-tasks", label: "My tasks", icon: CheckSquare },
            { id: "review", label: "Review queue", icon: ClipboardCheck },
            { id: "connect-mcp", label: "Connect MCP", icon: Plug },
          ]
        : [
            { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
            { id: "my-tasks", label: "My tasks", icon: CheckSquare },
            { id: "connect-mcp", label: "Connect MCP", icon: Plug },
          ];

  function handleSelect(id: AppScreen) {
    setMobileOpen(false);
    onNavigate(id);
  }

  function renderNavItems(isCollapsed: boolean) {
    return navItems.map((item) => {
      const Icon = item.icon;
      const active = screen === item.id;
      const button = (
        <button
          key={item.id}
          type="button"
          onClick={() => handleSelect(item.id)}
          aria-current={active ? "page" : undefined}
          className={cn(
            "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
            active
              ? "bg-sidebar-accent text-sidebar-accent-foreground"
              : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-sidebar-foreground",
            isCollapsed && "justify-center px-0"
          )}
        >
          <Icon className="size-4 shrink-0" />
          {!isCollapsed && <span className="truncate">{item.label}</span>}
        </button>
      );

      if (!isCollapsed) return button;

      return (
        <Tooltip key={item.id}>
          <TooltipTrigger asChild>{button}</TooltipTrigger>
          <TooltipContent side="right">{item.label}</TooltipContent>
        </Tooltip>
      );
    });
  }

  return (
    <TooltipProvider>
      <div className="flex min-h-screen w-full bg-background text-foreground">
        {/* Desktop Sidebar */}
        <aside
          className={cn(
            "sticky top-0 hidden h-screen shrink-0 flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-150 md:flex",
            collapsed ? "w-16" : "w-60"
          )}
        >
          <div
            className={cn(
              "flex h-14 items-center gap-2.5 border-b border-sidebar-border px-4",
              collapsed && "justify-center px-2"
            )}
          >
            <div className="flex size-7 shrink-0 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
              PT
            </div>
            {!collapsed && (
              <div className="flex min-w-0 flex-col">
                <span className="truncate text-sm font-semibold leading-tight text-sidebar-foreground">
                  Project Tracker
                </span>
                <span className="truncate text-[11px] text-muted-foreground">
                  {ROLE_LABELS[user.role]}
                </span>
              </div>
            )}
          </div>

          <nav
            className="flex flex-1 flex-col gap-1 p-2.5"
            aria-label="Primary navigation"
          >
            {renderNavItems(collapsed)}
          </nav>

          <div className="border-t border-sidebar-border p-2.5">
            <div
              className={cn(
                "flex items-center gap-2.5 rounded-lg p-1.5",
                collapsed && "justify-center"
              )}
            >
              <Avatar className="size-8">
                <AvatarFallback>{initialsFromName(user.name)}</AvatarFallback>
              </Avatar>
              {!collapsed && (
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium text-sidebar-foreground">
                    {user.name}
                  </p>
                  <p className="truncate text-[11px] text-muted-foreground">
                    {user.team ?? user.email}
                  </p>
                </div>
              )}
            </div>
          </div>
        </aside>

        {/* Main Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-background/95 px-4 backdrop-blur-xs md:px-6">
            <div className="flex min-w-0 items-center gap-2">
              {/* Mobile Drawer Trigger */}
              <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
                <SheetTrigger asChild>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    className="md:hidden"
                    aria-label="Open navigation menu"
                  >
                    <Menu className="size-4" />
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="p-0">
                  <div className="flex h-14 items-center gap-2.5 border-b border-sidebar-border px-4">
                    <div className="flex size-7 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
                      PT
                    </div>
                    <SheetTitle>Project Tracker</SheetTitle>
                  </div>
                  <nav
                    className="flex flex-1 flex-col gap-1 p-3"
                    aria-label="Mobile navigation"
                  >
                    {renderNavItems(false)}
                  </nav>
                  <div className="border-t border-sidebar-border p-3">
                    <div className="mb-3 flex items-center gap-2.5 px-1">
                      <Avatar className="size-8">
                        <AvatarFallback>{initialsFromName(user.name)}</AvatarFallback>
                      </Avatar>
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium">{user.name}</p>
                        <p className="truncate text-[11px] text-muted-foreground">
                          {ROLE_LABELS[user.role]}
                          {user.team ? ` · ${user.team}` : ""}
                        </p>
                      </div>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      className="w-full justify-start"
                      onClick={onLogout}
                    >
                      <LogOut className="size-4" />
                      Log out
                    </Button>
                  </div>
                </SheetContent>
              </Sheet>

              {/* Desktop Sidebar Collapse Toggle */}
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                className="hidden md:inline-flex"
                aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                onClick={() => setCollapsed((c) => !c)}
              >
                <PanelLeft className="size-4" />
              </Button>

              <Separator orientation="vertical" className="hidden h-4 md:block" />

              {/* Breadcrumbs */}
              <nav
                aria-label="Breadcrumb"
                className="flex min-w-0 items-center gap-1.5 text-sm"
              >
                <span className="hidden text-muted-foreground sm:inline">
                  Workspace
                </span>
                <ChevronRight className="hidden size-3.5 text-muted-foreground sm:inline" />
                <span
                  className={cn(
                    "truncate font-medium",
                    breadcrumbSub ? "text-muted-foreground" : "text-foreground"
                  )}
                >
                  {SCREEN_TITLES[screen]}
                </span>
                {breadcrumbSub && (
                  <>
                    <ChevronRight className="size-3.5 shrink-0 text-muted-foreground" />
                    <span className="truncate font-medium text-foreground">
                      {breadcrumbSub}
                    </span>
                  </>
                )}
              </nav>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              <ThemeToggle />
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    aria-label="Open account menu"
                    className="rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                  >
                    <Avatar className="size-8">
                      <AvatarFallback>{initialsFromName(user.name)}</AvatarFallback>
                    </Avatar>
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuLabel className="font-normal">
                    <div className="flex flex-col gap-0.5">
                      <span className="text-sm font-medium text-foreground">
                        {user.name}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {user.email}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {ROLE_LABELS[user.role]}
                        {user.team ? ` · ${user.team}` : ""}
                      </span>
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={() => handleSelect("connect-mcp")}>
                    <Plug className="size-4" />
                    Connect MCP
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={onLogout}>
                    <LogOut className="size-4" />
                    Log out
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </header>

          <main className="w-full min-w-0 flex-1 px-4 py-6 md:px-8 md:py-8">
            {children}
          </main>
        </div>
      </div>
    </TooltipProvider>
  );
}
