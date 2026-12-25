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
 * Unit tests for {@link KotlinComposeWhenFilter}.
 */
public class KotlinComposeWhenFilterTest extends FilterTestBase {

	private final KotlinComposeWhenFilter filter = new KotlinComposeWhenFilter();

	@Test
	public void should_filter_generated_throw_after_restart_group() {
		assertSnapshot(filter,
				"snapshots/KotlinComposeWhen/after_restart_group.txt");
	}

	@Test
	public void should_not_filter_when_a_jump_leads_to_the_throw() {
		assertSnapshot(filter, "snapshots/KotlinComposeWhen/jump_to_throw.txt");
	}

	@Test
	public void should_not_filter_a_handwritten_throw() {
		assertSnapshot(filter,
				"snapshots/KotlinComposeWhen/handwritten_throw.txt");
	}

}
