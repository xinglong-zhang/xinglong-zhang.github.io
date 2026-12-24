# Zhang Lab Website

Source code for the Zhang Lab website at
[xinglong-zhang.github.io](https://xinglong-zhang.github.io/) — computational
chemistry research at the Department of Chemistry, The Chinese University of
Hong Kong (CUHK).

The site is plain static HTML/CSS served by GitHub Pages. There is no build
step: whatever is merged into `main` goes live.

## Repository layout

| Path                                 | Contents                                      |
| ------------------------------------ | --------------------------------------------- |
| `index.html`                         | Home page                                     |
| `about.html`, `people.html`          | Lab and member pages                          |
| `research.html`, `publications.html` | Research overview and publication list        |
| `teaching.html`, `resources.html`    | Teaching and resources                        |
| `blog.html`, `blogs/`                | Blog index and individual posts               |
| `gallery.html`, `poster.html`        | Gallery and posters                           |
| `openings.html`                      | Open positions                                |
| `style.css`                          | Site-wide stylesheet                          |
| `images/`, `videos/`, `movies/`      | Media assets                                  |
| `pubs/`                              | Paper PDFs and supporting information         |
| `docs/`, `resources/`                | Other documents (e.g. journal club materials) |
| `sitemap.xml`                        | Sitemap (updated by a pre-commit hook)        |

## Prerequisites

You need:

- [Git](https://git-scm.com/)
- [Node.js](https://nodejs.org/) (provides `npx`, used to run
  [Prettier](https://prettier.io/) and [HTMLHint](https://htmlhint.com/))
- [Python 3](https://www.python.org/) and [pre-commit](https://pre-commit.com/)
  (a Python package)
- `make`

Optional: if a conda environment named `htmlenv` exists, the `Makefile` runs
the tools inside it automatically. One way to set it up:

```bash
conda create -n htmlenv -c conda-forge nodejs pre-commit
conda activate htmlenv
```

Or install the tools another way, for example:

```bash
brew install node pre-commit   # macOS
# or
pip install pre-commit
```

## Contributing

### 1. Fork and clone

Lab members with write access can clone the repository directly. Everyone else
should first [fork](https://github.com/xinglong-zhang/xinglong-zhang.github.io/fork)
it on GitHub, then clone the fork:

```bash
git clone git@github.com:<your-username>/xinglong-zhang.github.io.git
cd xinglong-zhang.github.io
git remote add upstream git@github.com:xinglong-zhang/xinglong-zhang.github.io.git
```

### 2. Install the pre-commit hooks

Do this once per clone:

```bash
pre-commit install
```

From then on, each `git commit` runs the hooks in `.pre-commit-config.yaml`:

- `scripts/compress_pdfs.py` shrinks newly added or changed PDFs, and keeps the
  smaller file only if every page still matches the original
- `scripts/compress_images.py` scales down newly added or changed JPEG and PNG
  images to the size the site needs, and removes camera metadata such as GPS
  location
- `make fmt` formats HTML, CSS and JS with Prettier
- `make lint` checks HTML with HTMLHint
- `scripts/update_sitemap.py` adds new pages and PDFs to `sitemap.xml`, removes
  deleted ones, and includes the updated file in your commit
- `make clean` deletes temporary files (`*.bak`, `*~`, `node_modules`, ...)

If Prettier or a compression script changes any file, the commit stops. Check
the changes, stage them and commit again:

```bash
git add -u
git commit
```

If HTMLHint reports errors, fix them and commit again.

To run every hook on the whole repository without committing:

```bash
pre-commit run --all-files
```

### 3. Create a branch

Keep your copy of `main` up to date and branch from it:

```bash
git checkout main
git pull upstream main     # or `git pull origin main` if you cloned directly
git checkout -b <short-descriptive-name>    # e.g. add-new-member, update-publications
```

### 4. Make your changes

- Edit the HTML/CSS files. Open the pages in a browser to check them; there is
  no build step. To preview with working relative links, you can run a local
  server:

  ```bash
  python3 -m http.server 8000
  # then open http://localhost:8000
  ```

- For HTML editing with a live preview, you can use an editor such as
  [Phoenix Code](https://phcode.io/) (the successor to Brackets,
  brackets.io). Open the repository folder in it and use **Live Preview**:
  the page in the preview updates as you edit and save.

- Put images in `images/` and PDFs in `pubs/` or `docs/`. Use short, lowercase
  names with underscores, and `.jpg` rather than `.jpeg`:
  - Papers: `<journal>_<year>_<volume>_<three_topic_words>`, shared by all files of
    one paper. Leave out the volume until the paper has one. For example:
    - `pubs/chem_2022_8_selective_saccharide_acylation.pdf` (article)
    - `pubs/chem_2022_8_selective_saccharide_acylation_si.pdf` (SI; use `_review`
      for a peer review file)
    - `pubs/xyz/chem_2022_8_selective_saccharide_acylation.zip` (structures)
    - `pubs/covers/chem_2022_8_selective_saccharide_acylation.jpg` (cover shown
      with the paper)
  - Journal club: `jc<number>_<yyyymmdd>_<first name>.pdf`
  - Photos: `<event>_<number>.jpg`, e.g. `images/visits/wuhan_1.jpg`
- JPEG and PNG images and PDFs are compressed for you when you commit, so keep
  your own copy of any original you need at full size. The size limit for each image folder is set in
  `scripts/compress_images.py`.
- Keep the style of the existing pages (header, navigation bar, footer).
- Give every image a short description, e.g.
  `<img src="images/visits/wuhan_1.jpg" alt="Talk in Wuhan, Dec 2024" />`.
- When you add a new page, link it from the navigation bar where needed.

You can also format and lint by hand at any time:

```bash
make fmt     # format with Prettier
make lint    # lint with HTMLHint
make help    # list all targets
```

Each page has a `<script type="application/ld+json">` block of schema.org
structured data for search engines. Don't edit it by hand: after you change
publications, people, gallery, resources or blog posts, regenerate it with

```bash
make jsonld
```

which runs `scripts/update_jsonld.py` on every page and then formats the result.

Don't edit `sitemap.xml` by hand either: it is updated when you commit. If it has
a merge conflict, accept either version and regenerate it with

```bash
make sitemap
```

### 5. Commit and push

```bash
git add <files>
git commit -m "Add <what you changed>"
git push -u origin <short-descriptive-name>
```

Write short commit messages that say what changed, e.g.
`Add Journal Club 38 materials` or `Update JACS paper`.

### 6. Open a pull request

1. Go to the repository on GitHub. A banner offers to **Compare & pull
   request** for the branch you just pushed; click it. (Or go to the
   **Pull requests** tab and click **New pull request**.)
2. Set the base to `xinglong-zhang/xinglong-zhang.github.io` `main` and the
   compare branch to your branch.
3. Give the PR a clear title, and in the description say what you changed and
   why. Add screenshots for visible layout changes.
4. Submit the PR. A maintainer will review it and may ask for changes. Push
   further commits to the same branch to update the PR.

Once the PR is merged into `main`, GitHub Pages rebuilds the site and the
changes appear within a few minutes.

### Checklist before opening a PR

- [ ] `pre-commit install` has been run in this clone
- [ ] `pre-commit run --all-files` passes
- [ ] Pages look right in a browser, and new links and images work
- [ ] No unrelated files (e.g. `.DS_Store`, `.idea/`) are included
