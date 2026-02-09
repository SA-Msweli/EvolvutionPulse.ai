# Git Workflow Guide

Best practices for using Git in EvoPulse.ai development.

## Branch Strategy

### Main Branches

#### `main`
- Production-ready code
- Protected branch (requires pull request review)
- All commits must be tested and reviewed
- Deployments happen from this branch

#### `develop`
- Integration branch for features
- Base branch for feature branches
- Should always be in working state
- Deployments to staging from this branch

### Feature Branches

#### Naming Convention
```
feature/<feature-name>
feature/user-authentication
feature/goal-creation
feature/offline-sync
```

#### Creating Feature Branch
```bash
# Update develop branch
git checkout develop
git pull origin develop

# Create feature branch
git checkout -b feature/your-feature-name
```

#### Working on Feature Branch
```bash
# Make changes
# Commit regularly
git add .
git commit -m "feat: Add feature description"

# Push to remote
git push origin feature/your-feature-name

# Keep up-to-date with develop
git fetch origin
git rebase origin/develop
```

### Bug Fix Branches

#### Naming Convention
```
fix/<issue-description>
fix/goal-deletion-error
fix/offline-sync-conflict
```

#### Creating Bug Fix Branch
```bash
# Create from main (for production bugs)
git checkout main
git pull origin main
git checkout -b fix/bug-description

# Or from develop (for development bugs)
git checkout develop
git pull origin develop
git checkout -b fix/bug-description
```

### Hotfix Branches

#### Naming Convention
```
hotfix/<issue-description>
hotfix/critical-api-error
```

#### Creating Hotfix Branch
```bash
# Always from main
git checkout main
git pull origin main
git checkout -b hotfix/critical-issue

# After fix, merge to both main and develop
git checkout main
git merge hotfix/critical-issue
git checkout develop
git merge hotfix/critical-issue
```

## Commit Messages

### Format
```
<type>(<scope>): <subject>

<body>

<footer>
```

### Type
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Code style (formatting, missing semicolons, etc.)
- `refactor`: Code refactoring
- `perf`: Performance improvement
- `test`: Adding or updating tests
- `chore`: Build process, dependencies, etc.

### Scope
- `auth`: Authentication
- `goals`: Goals feature
- `plans`: Plans feature
- `tasks`: Tasks feature
- `api`: API endpoints
- `db`: Database
- `mobile`: Mobile app
- `backend`: Backend
- `docs`: Documentation

### Subject
- Use imperative mood ("add" not "added")
- Don't capitalize first letter
- No period at end
- Maximum 50 characters

### Body
- Explain what and why, not how
- Wrap at 72 characters
- Separate from subject with blank line
- Use bullet points for multiple changes

### Footer
- Reference issues: `Closes #123`
- Reference related issues: `Related to #456`
- Breaking changes: `BREAKING CHANGE: description`

### Examples

#### Simple Commit
```
feat(goals): Add goal creation endpoint

Implement POST /api/v1/goals endpoint with validation
and Opik tracking for plan generation.

Closes #123
```

#### Complex Commit
```
refactor(api): Improve error handling

- Extract error handling to middleware
- Add custom exception classes
- Improve error response format
- Add request ID to all responses

This improves consistency and makes debugging easier.

Related to #456
```

#### Breaking Change
```
feat(api): Change response format

BREAKING CHANGE: Response format changed from:
{
  "data": {...}
}

To:
{
  "success": true,
  "data": {...},
  "error": null,
  "metadata": {...}
}

Closes #789
```

## Pull Request Process

### Creating Pull Request

1. **Push feature branch**
```bash
git push origin feature/your-feature-name
```

2. **Create pull request on GitHub**
   - Title: Clear, descriptive title
   - Description: Explain changes and why
   - Link related issues
   - Request reviewers

3. **Pull Request Template**
```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Related Issues
Closes #123

## Changes Made
- Change 1
- Change 2
- Change 3

## Testing
- [ ] Unit tests added
- [ ] Integration tests added
- [ ] All tests passing
- [ ] Manual testing done

## Checklist
- [ ] Code follows style guide
- [ ] Documentation updated
- [ ] No deprecation warnings
- [ ] Tests passing
- [ ] Ready for review
```

### Code Review

#### For Authors
- Respond to feedback promptly
- Make requested changes
- Push updates to same branch
- Request re-review when ready
- Keep pull request focused

#### For Reviewers
- Review within 24 hours
- Check code quality
- Verify tests are comprehensive
- Look for potential bugs
- Suggest improvements
- Approve when satisfied

### Merging Pull Request

1. **Ensure all checks pass**
   - Tests passing
   - Code review approved
   - No conflicts

2. **Merge to develop**
```bash
# On GitHub, click "Merge pull request"
# Or locally:
git checkout develop
git pull origin develop
git merge feature/your-feature-name
git push origin develop
```

3. **Delete feature branch**
```bash
# On GitHub, click "Delete branch"
# Or locally:
git branch -d feature/your-feature-name
git push origin --delete feature/your-feature-name
```

## Rebasing vs Merging

### Rebasing (Preferred for Feature Branches)
```bash
# Keep feature branch up-to-date
git fetch origin
git rebase origin/develop

# If conflicts, resolve them
git add .
git rebase --continue

# Force push to feature branch
git push origin feature/your-feature-name --force-with-lease
```

**Advantages**:
- Clean, linear history
- Easier to understand changes
- Easier to bisect for bugs

**Disadvantages**:
- Rewrites history
- Can be confusing for beginners

### Merging (For Integration Branches)
```bash
# Merge feature into develop
git checkout develop
git pull origin develop
git merge feature/your-feature-name
git push origin develop
```

**Advantages**:
- Preserves history
- Shows when changes were integrated
- Safer for shared branches

**Disadvantages**:
- Creates merge commits
- Can clutter history

## Handling Conflicts

### Rebase Conflicts
```bash
# Rebase and encounter conflict
git rebase origin/develop

# Resolve conflicts in files
# Edit conflicted files

# Stage resolved files
git add .

# Continue rebase
git rebase --continue

# Or abort if needed
git rebase --abort
```

### Merge Conflicts
```bash
# Merge and encounter conflict
git merge origin/develop

# Resolve conflicts in files
# Edit conflicted files

# Stage resolved files
git add .

# Complete merge
git commit -m "Merge branch 'develop' into feature/your-feature"

# Or abort if needed
git merge --abort
```

## Keeping Branches Updated

### Update Feature Branch from Develop
```bash
# Option 1: Rebase (preferred)
git fetch origin
git rebase origin/develop

# Option 2: Merge
git fetch origin
git merge origin/develop
```

### Update Develop from Main
```bash
# Merge main into develop
git checkout develop
git pull origin develop
git merge origin/main
git push origin develop
```

## Undoing Changes

### Undo Last Commit (Not Pushed)
```bash
# Keep changes
git reset --soft HEAD~1

# Discard changes
git reset --hard HEAD~1
```

### Undo Last Commit (Already Pushed)
```bash
# Create new commit that undoes changes
git revert HEAD

# Or force push (only if no one else has pulled)
git reset --hard HEAD~1
git push origin feature/your-feature-name --force-with-lease
```

### Undo Specific Commit
```bash
# Find commit hash
git log

# Revert specific commit
git revert <commit-hash>
```

### Discard Local Changes
```bash
# Discard changes in working directory
git checkout -- <file>

# Or discard all changes
git reset --hard HEAD
```

## Stashing Changes

### Save Work in Progress
```bash
# Stash changes
git stash

# List stashes
git stash list

# Apply stash
git stash apply

# Apply and remove stash
git stash pop

# Delete stash
git stash drop
```

## Cherry-Picking Commits

### Apply Specific Commit to Another Branch
```bash
# Find commit hash
git log

# Switch to target branch
git checkout target-branch

# Cherry-pick commit
git cherry-pick <commit-hash>

# If conflicts, resolve and continue
git add .
git cherry-pick --continue
```

## Tagging Releases

### Create Release Tag
```bash
# Create annotated tag
git tag -a v1.0.0 -m "Release version 1.0.0"

# Push tag
git push origin v1.0.0

# Or push all tags
git push origin --tags
```

### List Tags
```bash
# List all tags
git tag

# List tags matching pattern
git tag -l "v1.*"

# Show tag details
git show v1.0.0
```

## Useful Git Commands

### View History
```bash
# View commit history
git log

# View with graph
git log --graph --oneline --all

# View changes in commit
git show <commit-hash>

# View file history
git log -- <file>
```

### View Changes
```bash
# View unstaged changes
git diff

# View staged changes
git diff --staged

# View changes between branches
git diff develop..feature/your-feature
```

### Search History
```bash
# Search for commit message
git log --grep="keyword"

# Search for author
git log --author="name"

# Search for changes
git log -S "code"
```

### Clean Up
```bash
# Delete local branches
git branch -d <branch-name>

# Delete remote branches
git push origin --delete <branch-name>

# Clean up deleted remote branches
git fetch --prune

# Remove untracked files
git clean -fd
```

## Best Practices

1. **Commit Often**: Small, focused commits are easier to review and debug
2. **Write Good Messages**: Clear messages help future developers understand changes
3. **Keep Branches Focused**: One feature per branch
4. **Keep Branches Updated**: Regularly sync with develop
5. **Review Before Pushing**: Check your changes before pushing
6. **Test Before Committing**: Run tests before committing
7. **Use Branches for Everything**: Never commit directly to main or develop
8. **Delete Old Branches**: Clean up merged branches
9. **Communicate**: Let team know about major changes
10. **Follow Conventions**: Stick to naming and message conventions

## Troubleshooting

### Accidentally Committed to Wrong Branch
```bash
# Create new branch from current commit
git branch feature/correct-branch

# Reset current branch
git reset --hard HEAD~1

# Switch to correct branch
git checkout feature/correct-branch
```

### Accidentally Pushed to Wrong Branch
```bash
# Revert the commit
git revert <commit-hash>

# Or force push (only if no one else has pulled)
git reset --hard HEAD~1
git push origin <branch-name> --force-with-lease
```

### Lost Commits
```bash
# View reflog
git reflog

# Recover lost commit
git checkout <commit-hash>

# Or create branch from lost commit
git branch recovered-branch <commit-hash>
```

## Resources

- [Git Documentation](https://git-scm.com/doc)
- [GitHub Guides](https://guides.github.com/)
- [Conventional Commits](https://www.conventionalcommits.org/)
- [Git Flow](https://nvie.com/posts/a-successful-git-branching-model/)
