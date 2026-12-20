# Changelog

## Unreleased

- Run a shorter smoke check after ordinary merges while keeping full validation
  for release candidates.
- Stage Release Please releases after either a squash merge or a rebase merge.

## [1.4.1](https://github.com/nico97118/ReSprint/compare/v1.4.0...v1.4.1) (2026-12-20)


### Bug Fixes

* **reviews:** count only individual approvals toward ready-to-close ([1225a25](https://github.com/nico97118/ReSprint/commit/1225a258e7bb7087cc6a388b1c82d794efc70e65))

## [1.4.0](https://github.com/nico97118/ReSprint/compare/v1.3.0...v1.4.0) (2026-12-03)


### Features

* **cli:** remove direct report generation ([f7dc0ae](https://github.com/nico97118/ReSprint/commit/f7dc0aeeebf16ed23b522450a2a757f2f53cfeec))
* **distribution:** publish stable containers to GHCR ([0a2b285](https://github.com/nico97118/ReSprint/commit/0a2b28560ad507e3f305dca34c55736a8a1fdf16))
* **report:** show consumed time by Jira priority ([361740c](https://github.com/nico97118/ReSprint/commit/361740c1a1fb54f5e1d1cf41b6bfe13af34a1af4))


### Bug Fixes

* **distribution:** isolate release sources from the workflow checkout ([b5916dd](https://github.com/nico97118/ReSprint/commit/b5916ddf96fd9a6218a9e7d6eb2930de334141ed))
* **distribution:** preserve published GHCR version indexes ([6800bb9](https://github.com/nico97118/ReSprint/commit/6800bb9a15fb44c15140f5dfc0fbcd830b8e83ef))
* **export:** summarize sprint reports in Markdown ([f97ebc2](https://github.com/nico97118/ReSprint/commit/f97ebc2c58f90628113f10b0386c0a3f964792c7))
* **release:** stage release candidates after squash or rebase merges ([bdfd998](https://github.com/nico97118/ReSprint/commit/bdfd9984025ccd44e75b15df24887a80510f43dd))
* **report:** separate ready-to-close reviews in the recap ([22e49bc](https://github.com/nico97118/ReSprint/commit/22e49bc5a0c61983ab98d99c0df8c7df35b03b94))


### Performance Improvements

* **report:** initialize KPI charts when shown ([eee6071](https://github.com/nico97118/ReSprint/commit/eee6071aeeeab3ceb760ccc96fa400c5e49b5e20))
* **report:** initialize ticket tables on first activation ([ad8cbad](https://github.com/nico97118/ReSprint/commit/ad8cbad1f711a5b072ed604f241dc691b953d026))


### Documentation

* correct the report threshold configuration key ([8074b37](https://github.com/nico97118/ReSprint/commit/8074b37c3e2ec8c0b24a269a6a9d3317a0852e15))
* document installation from PyPI ([2a7ed5c](https://github.com/nico97118/ReSprint/commit/2a7ed5c2b7860ca372c9e1e4772ec0b8d89577a9))
* document Linux server installation without Docker ([f84f84f](https://github.com/nico97118/ReSprint/commit/f84f84f84649d6500dd7bf3c8ca47ccacc2cd086))

## [1.3.0](https://github.com/nico97118/ReSprint/compare/v1.3.0-beta.1...v1.3.0) (2026-12-02)


### Documentation

* **release:** prepare stable ReSprint 1.3.0 ([4b77985](https://github.com/nico97118/ReSprint/commit/4b77985145211c6fa63cc0888431e3515dbcdc44))
* **release:** prepare stable ReSprint 1.3.0 ([#25](https://github.com/nico97118/ReSprint/issues/25)) ([ff25c62](https://github.com/nico97118/ReSprint/commit/ff25c628fdc9045f99b63c2f203185f361246f3b))
* **testing:** spell out the distribution qualification matrix ([e4fd16f](https://github.com/nico97118/ReSprint/commit/e4fd16f765235b07e8aea36ad0f794409738eba7))

## 1.3.0-beta.1 (2026-12-02)


### Features

* **cli:** run ReSprint from a portable local profile ([b83fe70](https://github.com/nico97118/ReSprint/commit/b83fe70f8d48fd3e65531e52e2205997e921ab0a))


### Bug Fixes

* **ci:** isolate release qualification from shared caches ([9069e83](https://github.com/nico97118/ReSprint/commit/9069e8330d850e22af64a67f0e11d8e0fd3cc5f2))
* **ci:** run the release verifier from the workflow commit ([28417c9](https://github.com/nico97118/ReSprint/commit/28417c9e91fe9c7b4932c9d7bdcafc418fd16999))
* **demo:** bind loopback servers without reverse DNS ([c97db03](https://github.com/nico97118/ReSprint/commit/c97db03ebb38ba5050c0a6f15763afd05ab72ab9))
* **reviews:** prevent closure with unresolved change requests ([739e9e1](https://github.com/nico97118/ReSprint/commit/739e9e152c44c39f5dfacafb459c634437c7f366))
* **test:** clean up Windows smoke process trees ([7b29818](https://github.com/nico97118/ReSprint/commit/7b29818ac0b2bbc91a0941cd97f33ead45d7557c))


### Documentation

* add repository instructions for coding agents ([#17](https://github.com/nico97118/ReSprint/issues/17)) ([bd9ab85](https://github.com/nico97118/ReSprint/commit/bd9ab85e405c61df4816bad162ca84d772f82ae5))

## Changelog

Historical release notes remain on the [GitHub Releases page](https://github.com/nico97118/ReSprint/releases).
