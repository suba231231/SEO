import React, { useState } from "react";
import { Command, LogOut, Moon, Pencil, Plus, Sun, Trash2, User as UserIcon } from "lucide-react";
import { useTheme } from "../../context/ThemeContext";
import type { Project, User } from "../../types";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";
import { DropdownMenu, Modal } from "../ui/Overlays";
import { Combobox } from "../ui/Select";

export const TopBar: React.FC<{
  projects: Project[];
  selectedProjectId: string;
  onSelectProject: (id: string) => void;
  onCreateProject: (name: string) => Promise<void>;
  onRenameProject: (id: string, name: string) => Promise<void>;
  onDeleteProject: (id: string) => Promise<void>;
  onOpenCommandPalette: () => void;
  user: User;
  onLogout: () => void;
}> = ({
  projects,
  selectedProjectId,
  onSelectProject,
  onCreateProject,
  onRenameProject,
  onDeleteProject,
  onOpenCommandPalette,
  user,
  onLogout,
}) => {
  const { theme, toggleTheme } = useTheme();
  const [modalOpen, setModalOpen] = useState(false);
  const [renameOpen, setRenameOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [editName, setEditName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const currentProject = projects.find((p) => p.id === selectedProjectId);

  async function submitNewProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    setSubmitting(true);
    try {
      await onCreateProject(newName.trim());
      setNewName("");
      setModalOpen(false);
    } finally {
      setSubmitting(false);
    }
  }

  async function submitRenameProject(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId || !editName.trim()) return;
    setSubmitting(true);
    try {
      await onRenameProject(selectedProjectId, editName.trim());
      setRenameOpen(false);
    } finally {
      setSubmitting(false);
    }
  }

  async function confirmDeleteProject() {
    if (!selectedProjectId) return;
    setSubmitting(true);
    try {
      await onDeleteProject(selectedProjectId);
      setDeleteOpen(false);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <header className="topbar">
        <div className="row" style={{ gap: 10 }}>
          <Combobox
            ariaLabel="Select project"
            placeholder="Select project..."
            value={selectedProjectId}
            onChange={onSelectProject}
            options={projects.map((p) => ({ value: p.id, label: p.name }))}
          />
          <Button variant="secondary" onClick={() => setModalOpen(true)}>
            <Plus size={15} /> New project
          </Button>
          {currentProject && (
            <>
              <Button
                variant="icon"
                aria-label="Rename project"
                title="Rename project"
                onClick={() => {
                  setEditName(currentProject.name);
                  setRenameOpen(true);
                }}
              >
                <Pencil size={14} />
              </Button>
              <Button
                variant="icon"
                aria-label="Delete project"
                title="Delete project"
                onClick={() => setDeleteOpen(true)}
              >
                <Trash2 size={14} />
              </Button>
            </>
          )}
        </div>

        <div className="row" style={{ gap: 8 }}>
          <Button
            variant="secondary"
            size="sm"
            aria-label="Open command palette"
            onClick={onOpenCommandPalette}
          >
            <Command size={14} />
            <span>Search</span>
            <kbd className="mono muted" style={{ fontSize: "11px", marginLeft: 4 }}>Ctrl K</kbd>
          </Button>
          <Button
            variant="icon"
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            onClick={toggleTheme}
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </Button>
          <DropdownMenu
            trigger={
              <Button variant="secondary" size="sm" aria-label="User menu">
                <UserIcon size={14} />
                <span>{user.email.split("@")[0]}</span>
              </Button>
            }
            items={[
              { label: `Signed in as ${user.email}`, onClick: () => {} },
              { label: "Sign out", onClick: onLogout, danger: true },
            ]}
          />
        </div>
      </header>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create New Project">
        <form onSubmit={submitNewProject} style={{ display: "grid", gap: 16 }}>
          <Input
            label="Project name"
            placeholder="e.g. Acme Cloud Security"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            required
            autoFocus
          />
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button type="button" variant="ghost" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Create Project
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={renameOpen} onClose={() => setRenameOpen(false)} title="Rename Project">
        <form onSubmit={submitRenameProject} style={{ display: "grid", gap: 16 }}>
          <Input
            label="Project name"
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
            required
            autoFocus
          />
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button type="button" variant="ghost" onClick={() => setRenameOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Save Name
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete Project">
        <div style={{ display: "grid", gap: 16 }}>
          <p className="muted" style={{ margin: 0 }}>
            Delete <strong style={{ color: "var(--text-primary)" }}>{currentProject?.name}</strong> and all its sites, crawls, issues, and briefs? This cannot be undone.
          </p>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button type="button" variant="ghost" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button type="button" variant="danger" loading={submitting} onClick={confirmDeleteProject}>
              Delete Project
            </Button>
          </div>
        </div>
      </Modal>
    </>
  );
};
