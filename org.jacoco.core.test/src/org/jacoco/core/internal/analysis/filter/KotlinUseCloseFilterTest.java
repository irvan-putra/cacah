/*******************************************************************************
 * Copyright (c) 2009, 2026 Mountainminds GmbH & Co. KG and Contributors
 * This program and the accompanying materials are made available under
 * the terms of the Eclipse Public License 2.0 which is available at
 * https://www.eclipse.org/legal/epl-2.0
 *
 * SPDX-License-Identifier: EPL-2.0
 *
 *******************************************************************************/
package org.jacoco.core.internal.analysis.filter;

import org.junit.Test;

/**
 * Unit tests for {@link KotlinUseCloseFilter}.
 */
public class KotlinUseCloseFilterTest extends FilterTestBase {

	private final KotlinUseCloseFilter filter = new KotlinUseCloseFilter();

	@Test
	public void should_filter_inlined_close_path_of_use() {
		assertSnapshot(filter, "snapshots/KotlinUseClose/after_use.txt");
	}

	@Test
	public void should_not_filter_a_handwritten_close_and_rethrow() {
		assertSnapshot(filter,
				"snapshots/KotlinUseClose/handwritten_finally.txt");
	}

}
