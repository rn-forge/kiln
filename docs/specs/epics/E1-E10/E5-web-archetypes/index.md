# E5 — The web archetypes

When you start a web repository, you choose the Python framework behind its API.
Choose FastAPI and kiln gives you an API that runs. Choose Django, the other
framework kiln knows, and you get no starter code, so you would have to set up
the Django project yourself. The work left in this epic would close that gap.

It concerns two *archetypes*, which are the kinds of repository kiln can create:
`python-web-api`, an API on its own, and `python-web-app`, an API with a
frontend beside it. The rest of the epic has shipped and is part of
[E31](../../E31-E40/E31-archetypes/index.md).

|  |  |
| -- | -- |
| **State** | Active |
| **Start Date** | 2026-09-26 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F5.4 — The Django scaffold](F5.4-django-scaffold.md) | New | deferred | 1 New |

<!-- END derived features -->

[F5.4](F5.4-django-scaffold.md) is the one open feature. It waits for a real
repository that needs Django. Until there is one, this epic asks nothing of you.
