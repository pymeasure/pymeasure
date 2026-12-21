############
Contributing
############

Contributions to the instrument repository and the main code base are highly encouraged. This section outlines the basic work-flow for new contributors.

Using the development version
=============================

New features are added to the development version of PyMeasure, hosted on `GitHub`_. We use `Git version control`_ to track and manage changes to the source code. On Windows, we recommend using `GitHub Desktop`_. Make sure you have an appropriate version of Git (or GitHub Desktop) installed and that you have a GitHub account.

.. _GitHub: https://github.com/
.. _Git version control: https://git-scm.com/
.. _GitHub Desktop: https://git-scm.com/downloads

Make sure :code:`git --version` works from command line. If you are using Github Desktop, you may need to add Git to your path in each terminal window.
On windows anaconda prompt it would be :code:`set PATH="C:\Users\<USERNAME>\AppData\Local\GitHubDesktop\app-<#######>\resources\app\git\cmd";%PATH%`

In order to add your feature, you need to first `fork`_ PyMeasure. This will create a copy of the repository under your GitHub account.

.. _fork: https://help.github.com/articles/fork-a-repo/

The instructions below assume that you have set up Anaconda, as described in the :doc:`Quick Start guide <../quick_start>` and describe the terminal commands necessary. If you are using GitHub Desktop, take a look through `their documentation`_ to understand the corresponding steps.

.. _their documentation: https://help.github.com/desktop/

After forking, check that :code:`pymeasure` appears in your GitHub account. To clone your fork,
replace :code:`your-github-username` below with your own GitHub username and
:code:`/path/for/code` with the folder where you want to keep the clone.

.. code-block:: bash

    cd /path/for/code
    git clone https://github.com/your-github-username/pymeasure.git

If you had already installed PyMeasure using :code:`pip`, make sure to uninstall it before continuing.

.. code-block:: bash

    pip uninstall pymeasure

Install PyMeasure in the editable mode and select optional extras.

.. code-block:: bash

    cd /path/for/code/pymeasure
    pip install -e .[gui,tests,docs]

The ``-e`` will allow you to edit the files of PyMeasure and see the changes reflected.
The square brackets include extra groups that allow you to run tests and build the documentation locally.
Make sure to reset your notebook kernel or Python console when doing so.
Now you have your own copy of the development version of PyMeasure installed!

Depending on your Python installation you may get an error messages saying that the file setup.py is missing or similar.
Updating pip may solve the problem.

.. code-block:: bash

    python -m pip install pip --upgrade

Working on a new feature
========================

We use branches in Git to allow multiple features to be worked on simultaneously, without causing conflicts. The master branch contains the stable development version. Instead of working on the master branch, you will create your own branch off the master and merge it back into the master when you are finished.

Create a new branch for your feature before editing the code. For example, if you want to add the new instrument "Extreme 5000" you will make a new branch "dev/extreme-5000".

.. code-block:: bash

    git branch dev/extreme-5000

You can also `make a new branch`_ on GitHub. If you do so, you will have to fetch these changes before the branch will show up on your local computer.

.. code-block:: bash

    git fetch

.. _make a new branch: https://help.github.com/articles/creating-and-deleting-branches-within-your-repository/

Once you have created the branch, change your current branch to match the new one.

.. code-block:: bash

    git checkout dev/extreme-5000

Now you are ready to write your new feature and make changes to the code. To ensure consistency, please follow the :doc:`coding standards for PyMeasure <coding_standards>`. Use :code:`git status` to check on the files that have been changed. As you go, commit your changes and push them to your fork.

.. code-block:: bash

    git add file-that-changed.py
    git commit -m "A short description about what changed"
    git push

Making a pull request
=====================

While you are working, it is helpful to start a pull request (PR) targeting the :code:`master` branch of :code:`pymeasure/pymeasure`. This will allow you to discuss your feature with other contributors. We encourage you to start this pull request already after your first commit.
You may mark a pull request as a draft, if it is in an early state.

`Start a pull request`_ on the `PyMeasure GitHub page`_.

.. _`Start a pull request`: https://help.github.com/articles/using-pull-requests/
.. _PyMeasure GitHub page: https://github.com/pymeasure/pymeasure

There is some automation in place to run the unit tests and check some coding standards. Annotations in the "Files changed" tab indicate problems for you to correct (e.g. linting or docstring warnings).

Your pull-request will be reviewed by the PyMeasure maintainers. Frequently there is some iteration and discussion based on that feedback until a pull request can be merged. This will happen either in the conversation tab or in inline code comments.

Be aware that due to maintainer manpower limitations it might take a long time until PRs get reviewed and/or merged.
In general, review effort scales badly with PR size. Therefore, **smaller PRs are much preferred** — see :ref:`contribution-standards` for details.

If you placed your contribution in a separate branch as suggested above, you can easily use your contribution in the meantime -- just check out your feature branch instead of `master`.

.. _pull-request-titles:

Pull request titles
===================

Pull request titles are used as the base for the release notes.
They should be human-readable changelog entries that describe the change for users,
not branch names or implementation notes.

- Start with a capitalized imperative verb, such as ``Add``, ``Fix``, ``Remove``,
  ``Deprecate``, ``Update``, ``Replace``, ``Improve``, or ``Document``.
- Name the affected instrument, subsystem, or user-facing feature/behavior.
- Describe the user-visible change rather than implementation or review-process details.
- Do not use conventional-commit prefixes (such as ``fix:`` or ``feat(scope):``),
  issue numbers, or a trailing period.
- Update the title if the scope of the pull request changes.
  Maintainers may retitle a pull request before merging so that it works as a changelog entry.

Good titles:

- ``Add Keysight 34461A instrument driver``
- ``Fix timeout handling in SerialAdapter``
- ``Remove deprecated visatype helpers``

Bad titles:

- ``dev/keysight-34461a``
- ``fix: adapter stuff``
- ``Update files per review comments``

.. _contribution-standards:

Contribution standards
======================

All contributions (human or AI-assisted) must:

1. Adhere to the :doc:`coding standards </dev/coding_standards>`.
2. Be reviewed *by the contributor* before submission.
3. Focus on **single logical changes** — avoid "shotgun" PRs. Try to limit your
   contribution to one "aspect", e.g. one instrument (or a few if closely
   related), one bug fix, or one feature.
4. Respect reviewer time through clear documentation and atomic commits.

**For AI-assisted contributions:**

- Treat AI as a pair programmer — *you* are responsible for its output.
- Code must pass the same review bar as human-written contributions.
- PRs showing signs of unreviewed generation (e.g. hallucinated APIs,
  style inconsistencies, boilerplate that doesn't match the codebase)
  may be rejected with reference to these guidelines.

.. hint::

   Remember: Your name goes on the commit. Whether you wrote code with a
   keyboard, Copilot, or ChatGPT, *you* own its quality.

Unit testing
============

Unit tests are run each time a new commit is made to a branch. The purpose is to catch changes that break the current functionality, by testing each feature unit. PyMeasure relies on `pytest`_ to preform these tests, which are run on TravisCI and Appveyor for Linux/macOS and Windows respectively.

Running the unit tests while you develop is highly encouraged. This will ensure that you have a working contribution when you create a pull request.

.. code-block:: bash

    pytest

If your feature can be tested, unit tests are required. This will ensure that your features keep working as new features are added.

.. _`pytest`: http://pytest.org/latest/

Now you are familiar with all the pieces of the PyMeasure development work-flow. We look forward to seeing your pull-request!
