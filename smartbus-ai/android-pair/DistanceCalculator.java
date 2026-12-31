/*
 * Copyright 2014 - 2026 Anton Tananaev (anton@traccar.org)
 * Copyright 2016 Andrey Kunitsyn (andrey@traccar.org)
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
// Modified for SmartBus: retain coordinate distance only.
package org.smartbus.chennai.lite;
public final class DistanceCalculator {

    private DistanceCalculator() {}

    private static final double EQUATORIAL_EARTH_RADIUS = 6378137.0;
    private static final double DEG_TO_RAD = Math.PI / 180;

    public static double distance(double lat1, double lon1, double lat2, double lon2) {
        double dlong = (lon2 - lon1) * DEG_TO_RAD;
        double dlat = (lat2 - lat1) * DEG_TO_RAD;
        double sinDlat = Math.sin(dlat / 2);
        double sinDlong = Math.sin(dlong / 2);
        double a = sinDlat * sinDlat
                + Math.cos(lat1 * DEG_TO_RAD) * Math.cos(lat2 * DEG_TO_RAD) * sinDlong * sinDlong;
        double c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
        return EQUATORIAL_EARTH_RADIUS * c;
    }

}
